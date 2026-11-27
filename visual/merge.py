"""Correlação entre telas e história, validação da revisão do usuário e aplicação no cálculo.

Regra (SPEC RF4): para cada tipo de elemento conta-se max(menções no texto, elementos confirmados nas
telas). Imagens só alteram Elementos de interface; nada dinâmico sem marcação do usuário.
"""

import re
import unicodedata

from local_classifier import decide_interface

from . import ELEMENT_TYPES, SCREEN_KINDS

MAX_SCREENS = 6
MAX_ELEMENTS = 60
MAX_LABEL = 80

TYPE_TERMS = {
    "input": ("campo", "campos"), "button": ("botao", "botoes"), "checkbox": ("checkbox",), "table": ("tabela", "tabelas"),
    "list": ("lista", "listas"), "card": ("card", "cards"), "modal": ("modal", "popup"), "message": ("mensagem",),
    "link": ("link", "links"),
}


def norm(text):
    decomposed = unicodedata.normalize("NFKD", (text or "").lower())
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", plain)).strip()


def element_key(element):
    label = norm(element.get("label"))
    return (element["type"], label) if label else None


def annotate(screens, story):
    """Prepara a sugestão para a revisão: ids, repetição entre telas e menções na história."""
    story_text = f" {norm(story)} "
    seen = {}
    for screen in screens:
        for position, element in enumerate(screen["elements"], start=1):
            element.pop("box", None)
            element["id"] = f"t{screen['index']}-{position}"
            key = element_key(element)
            if key:
                seen.setdefault(key, []).append(screen["index"])
    for screen in screens:
        for element in screen["elements"]:
            key = element_key(element)
            others = [index for index in seen.get(key, []) if index != screen["index"]] if key else []
            element["also_in"] = sorted(set(others))
            label = norm(element.get("label"))
            # O próprio rótulo aparece no texto (ex.: "CPF").
            element["mentioned_in_story"] = bool(label and len(label) >= 3 and f" {label} " in story_text)
            # Só o tipo aparece no texto (ex.: "campos", "tabela"): pela regra do maior valor, não soma em dobro.
            element["type_in_story"] = any(f" {term} " in story_text for term in TYPE_TERMS.get(element["type"], ()))


def sanitize_review(raw):
    """Valida a revisão enviada pelo navegador. Retorna (review, erro)."""
    if not isinstance(raw, dict) or not isinstance(raw.get("screens"), list):
        return None, "Revisão das telas em formato inválido."
    screens, seen_index, total = [], set(), 0
    for item in raw["screens"][:MAX_SCREENS]:
        if not isinstance(item, dict):
            continue
        index = item.get("index")
        if isinstance(index, bool) or not isinstance(index, int) or not 1 <= index <= MAX_SCREENS or index in seen_index:
            continue
        seen_index.add(index)
        kind = item.get("kind") if item.get("kind") in SCREEN_KINDS else "alteracao"
        elements = []
        for element in item.get("elements") if isinstance(item.get("elements"), list) else []:
            if not isinstance(element, dict):
                continue
            total += 1
            if total > MAX_ELEMENTS:
                return None, f"A revisão aceita no máximo {MAX_ELEMENTS} elementos no total."
            element_type = element.get("type") if element.get("type") in ELEMENT_TYPES else "other"
            label = element.get("label") if isinstance(element.get("label"), str) else ""
            elements.append({
                "type": element_type,
                "label": re.sub(r"\s+", " ", label).strip()[:MAX_LABEL],
                "include": element.get("include") is True,
                "dynamic": element.get("dynamic") is True,
                "hints": [h[:200] for h in element.get("hints", []) if isinstance(h, str)][:3] if isinstance(element.get("hints"), list) else [],
            })
        status = "analisada" if item.get("status") != "nao_analisada" else "nao_analisada"
        screens.append({"index": index, "kind": kind, "status": status, "elements": elements,
                        "hints": [h[:200] for h in item.get("hints", []) if isinstance(h, str)][:5] if isinstance(item.get("hints"), list) else [],
                        "limitations": [h[:200] for h in item.get("limitations", []) if isinstance(h, str)][:6] if isinstance(item.get("limitations"), list) else []})
    screens.sort(key=lambda s: s["index"])
    return {"screens": screens}, None


def confirmed_elements(review):
    """Elementos confirmados fora de telas de contexto, sem repetição entre telas."""
    unique, result = set(), []
    for screen in review["screens"]:
        if screen["kind"] == "contexto":
            continue
        for element in screen["elements"]:
            if not element["include"]:
                continue
            key = element_key(element)
            if key and key in unique:
                for existing in result:
                    if element_key(existing) == key and screen["index"] not in existing["screens"]:
                        existing["screens"].append(screen["index"])
                        existing["dynamic"] = existing["dynamic"] or element["dynamic"]
                continue
            if key:
                unique.add(key)
            result.append({**element, "screens": [screen["index"]]})
    return result


def apply_review(interface_engine, review):
    """Recalcula Elementos de interface combinando a história com as telas confirmadas."""
    story = interface_engine["story_counts"]
    confirmed = confirmed_elements(review)
    visual_counts = {}
    for element in confirmed:
        visual_counts[element["type"]] = visual_counts.get(element["type"], 0) + 1

    types = set(story["by_type"]) | set(visual_counts)
    combined = {kind: max(story["by_type"].get(kind, 0), visual_counts.get(kind, 0)) for kind in types}
    elements = sum(combined.values())
    dynamic_confirmed = sum(1 for element in confirmed if element["dynamic"])
    dynamics = max(story["dynamics"], dynamic_confirmed)
    new_screens = [s["index"] for s in review["screens"] if s["kind"] == "nova"]
    new_context = story["new_context"] or bool(new_screens)
    has_evidence = not interface_engine["no_evidence"] or bool(confirmed) or bool(new_screens)

    decision = decide_interface(elements, dynamics, new_context, has_evidence)
    size, rule = decision if decision else ("XS", "nenhuma tela ou elemento citado → XS")
    rule = f"{rule} (por tipo, maior valor entre texto e telas confirmadas)"

    counts_text = ", ".join(f"{count} {ELEMENT_TYPES[kind].lower()}" for kind, count in sorted(visual_counts.items())) or "nenhum"
    technical = (
        f"{interface_engine['technical_justification']} Telas confirmadas: {counts_text}. "
        f"Total combinado por tipo: {elements}; dinâmicos: {dynamics}; nova tela: {'sim' if new_context else 'não'}."
    )
    indicators = [
        {"key": "element", "name": "Elementos de interface (maior valor por tipo entre texto e telas)", "value": elements},
        {"key": "visual", "name": "Elementos confirmados nas telas", "value": len(confirmed)},
        {"key": "dynamic", "name": "Sinais dinâmicos (texto ou marcados pelo usuário)", "value": dynamics},
        {"key": "new_context", "name": "Nova tela/contexto", "value": "sim" if new_context else "não"},
    ]
    return {
        **interface_engine,
        "size": size,
        "rule": rule,
        "indicators": indicators,
        "no_evidence": not has_evidence,
        "technical_justification": technical,
        "visual": {
            "story_size": interface_engine["size"],
            "confirmed": confirmed,
            "visual_counts": visual_counts,
            "combined_counts": combined,
            "new_screens": new_screens,
            "dynamic_confirmed": dynamic_confirmed,
        },
    }

"""Transforma o resultado de um motor de classificação (local ou IA) em uma análise legível.

Não altera tamanhos nem pontos: recebe-os prontos e só produz textos, fatores e distribuição.
"""

import re
import unicodedata

CATEGORIES = ("business_rules", "interface_elements", "boundaries")

LABELS = {
    "business_rules": "Regras de negócio",
    "interface_elements": "Elementos de interface",
    "boundaries": "Integrações e fronteiras",
}

LEVELS = {
    "XS": "complexidade mínima",
    "S": "complexidade baixa",
    "M": "complexidade moderada",
    "L": "complexidade alta",
    "XL": "complexidade muito alta",
}

FACTOR_TYPES = ("fato", "indicio", "inferencia")
MAX_FACTORS = 4
MAX_SNIPPET = 140

# Ordem de prioridade e descrição de negócio de cada grupo de sinais do motor local.
FACTOR_GROUPS = {
    "business_rules": [
        ("decision", "Decisão condicional no processo"),
        ("alternative_flow", "Fluxo alternativo previsto"),
        ("exception", "Tratamento de erro ou exceção"),
        ("step", "Processo com etapas encadeadas"),
        ("formula", "Cálculo ou validação de negócio"),
    ],
    "interface_elements": [
        ("new_context", "Nova tela ou novo contexto de interface"),
        ("dynamic", "Comportamento dinâmico na tela"),
        ("element", "Elementos de interface citados"),
    ],
    "boundaries": [
        ("remote", "Integração com sistema externo"),
        ("ephemeral", "Troca pontual de informação (consulta, pagamento ou autorização)"),
        ("device", "Uso de dispositivo físico"),
    ],
}

JUSTIFICATIONS = {
    "business_rules": {
        "XS": "A história traz apenas cálculos ou validações simples, sem etapas nem decisões.",
        "S": "A história descreve um processo em etapas, sem decisões condicionais.",
        "M": "A história traz poucas decisões condicionais no processo.",
        "L": "A história combina várias decisões condicionais e/ou muitas etapas.",
        "XL": "A história tem muitas etapas e muitas decisões, acima do nível alto da matriz.",
    },
    "interface_elements": {
        "XS": "Poucos elementos estáticos em uma tela que já existe.",
        "S": "Poucos elementos estáticos em uma tela ou contexto novo.",
        "M": "Tela com alguns elementos dinâmicos.",
        "L": "Muitos elementos de interface ou vários comportamentos dinâmicos.",
        "XL": "Interface extensa, com muitos elementos e comportamentos dinâmicos.",
    },
    "boundaries": {
        "XS": "Os dados não saem da aplicação.",
        "S": "A história envolve um dispositivo físico, sem integração com sistemas remotos.",
        "M": "Há integração com sistema remoto para troca contínua de informações.",
        "L": "Há integração com sistema remoto envolvendo consulta, pagamento ou autorização pontual.",
        "XL": "Há integrações com vários sistemas externos, incluindo trocas pontuais.",
    },
}

NO_EVIDENCE = {
    "business_rules": "A história não descreve regras, etapas ou decisões. Classificada no nível mínimo por falta de evidência.",
    "interface_elements": "A história não menciona telas ou elementos de interface. Classificada no nível mínimo por falta de evidência.",
    "boundaries": "A história não cita integrações, serviços externos ou dispositivos. Classificada no nível mínimo por falta de evidência.",
}

# Só há menções indiretas (ex.: tratamento de erro, "filtrar", "consultar"), insuficientes para subir o nível.
WEAK_EVIDENCE = {
    "business_rules": "Há apenas menções pontuais, como tratamento de erro, sem regras, etapas ou decisões que elevem o nível. Classificada no nível mínimo.",
    "interface_elements": "Há apenas menções indiretas à interface, sem telas ou elementos citados. Classificada no nível mínimo.",
    "boundaries": "Há apenas menções indiretas, sem integração ou dispositivo citado. Classificada no nível mínimo.",
}

# Tamanhos sem descrição própria no documento BCP: em CRITERIA (app.py) o texto é uma instrução
# para a IA ("use quando..."). Para o usuário, mostramos uma descrição equivalente.
CRITERIA_DISPLAY = {
    ("business_rules", "XL"): "Acima do nível L: muitas etapas combinadas com muitos pontos de decisão (nível sem descrição própria no documento BCP).",
    ("interface_elements", "L"): "Acima do nível M: mais de 5 elementos ou vários elementos dinâmicos (nível sem descrição própria no documento BCP).",
    ("interface_elements", "XL"): "Interface complexa, com muitos elementos dinâmicos e sofisticados (nível sem descrição própria no documento BCP).",
    ("boundaries", "XL"): "Acima do nível L: várias integrações remotas com trocas pontuais (nível sem descrição própria no documento BCP).",
}


def display_criterion(category, size, criterion):
    text = CRITERIA_DISPLAY.get((category, size), criterion)
    return text[:1].upper() + text[1:]


NO_EVIDENCE_TOPIC = {
    "business_rules": "regras de negócio",
    "interface_elements": "interface",
    "boundaries": "integrações",
}


# ---------------------------------------------------------------------------
# Números
# ---------------------------------------------------------------------------

def distribution(values):
    """Porcentagem de cada dimensão, inteira, somando exatamente 100 (método do maior resto)."""
    total = sum(values[category] for category in CATEGORIES)
    if total <= 0:
        return {category: 0 for category in CATEGORIES}
    exact = {category: values[category] * 100 / total for category in CATEGORIES}
    result = {category: int(exact[category]) for category in CATEGORIES}
    missing = 100 - sum(result.values())
    by_remainder = sorted(CATEGORIES, key=lambda category: (-(exact[category] - result[category]), CATEGORIES.index(category)))
    for category in by_remainder[:missing]:
        result[category] += 1
    return result


def main_dimensions(values):
    highest = max(values[category] for category in CATEGORIES)
    return [category for category in CATEGORIES if values[category] == highest]


# ---------------------------------------------------------------------------
# Trechos da história
# ---------------------------------------------------------------------------

def extract_snippet(story, start, end):
    """Frase da história que contém [start, end), recortada para leitura rápida."""
    left = max(story.rfind(separator, 0, start) for separator in ".!?;\n")
    right_candidates = [position for position in (story.find(separator, end) for separator in ".!?;\n") if position != -1]
    sentence_start = left + 1
    sentence_end = min(right_candidates) if right_candidates else len(story)
    sentence = story[sentence_start:sentence_end]

    # Remove numeração de lista ("1. ", "- ") e espaços nas pontas, preservando o texto literal.
    leading = re.match(r"\s*(?:(?:\d+[.)]|[-*•])\s+)?", sentence)
    sentence_start += leading.end()
    sentence = story[sentence_start:sentence_end].rstrip()

    if len(sentence) <= MAX_SNIPPET:
        return sentence
    # Janela centrada no termo encontrado.
    relative = start - sentence_start
    window_start = max(0, min(relative - MAX_SNIPPET // 2, len(sentence) - MAX_SNIPPET))
    cut = sentence[window_start:window_start + MAX_SNIPPET]
    # Evita cortar palavras ao meio.
    if window_start > 0 and " " in cut:
        cut = cut[cut.index(" ") + 1:]
    if window_start + MAX_SNIPPET < len(sentence) and " " in cut:
        cut = cut[:cut.rindex(" ")]
    return cut.strip()


def _squash(text):
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(character for character in decomposed if not unicodedata.combining(character))
    return re.sub(r"\s+", " ", without_accents).strip()


def snippet_in_story(snippet, story):
    """O trecho existe na história (ignorando maiúsculas, acentos e espaços repetidos)?"""
    return bool(snippet) and _squash(snippet) in _squash(story)


# ---------------------------------------------------------------------------
# Fatores
# ---------------------------------------------------------------------------

def _original_terms(story, matches, limit=5):
    seen = []
    for match in matches:
        term = story[match["start"]:match["end"]].strip()
        if term and term.lower() not in [item.lower() for item in seen]:
            seen.append(term)
    return seen[:limit]


def _best_match(matches):
    facts = [match for match in matches if match["strength"] == "fato"]
    return (facts or matches)[0]


def build_local_factors(category, engine, story):
    signals = engine["signals"]
    factors = []
    for group, description in FACTOR_GROUPS[category]:
        if group not in signals:
            continue
        matches = signals[group]["matches"]
        best = _best_match(matches)
        tipo = "fato" if best["strength"] == "fato" else "indicio"
        if group == "element":
            description = f"{description}: {', '.join(_original_terms(story, matches))}"
        elif group == "remote" and engine.get("systems"):
            description = f"Integração com sistema externo: {', '.join(engine['systems'])}"
        factors.append({"descricao": description, "tipo": tipo, "trecho": extract_snippet(story, best["start"], best["end"])})

    # Inferências que explicam o tamanho quando um sinal está ausente.
    if category == "interface_elements" and not engine["no_evidence"] and "new_context" not in signals:
        factors.append({
            "descricao": "Sem menção a tela nova: considerada alteração em tela existente",
            "tipo": "inferencia",
            "trecho": "",
        })
    if category == "boundaries" and "remote" in signals and "ephemeral" not in signals:
        factors.append({
            "descricao": "Sem consulta ou transação pontual citada: troca de informação considerada contínua",
            "tipo": "inferencia",
            "trecho": "",
        })

    factors.sort(key=lambda factor: FACTOR_TYPES.index(factor["tipo"]))
    return factors[:MAX_FACTORS]


def normalize_source(value, screen_count):
    """"texto" → "Texto"; "Tela N" válida → "Tela N"; qualquer outra coisa → "". Sem imagens, sempre ""."""
    if not screen_count or not isinstance(value, str):
        return ""
    value = value.strip().lower()
    if value == "texto":
        return "Texto"
    match = re.fullmatch(r"tela\s*(\d+)", value)
    if match and 1 <= int(match.group(1)) <= screen_count:
        return f"Tela {int(match.group(1))}"
    return ""


def sanitize_ai_factors(factors, story, screen_count=0):
    """Fatores vindos da IA: tipo fora do domínio vira indício; trecho que não está na história é removido.

    Trechos atribuídos a uma tela são texto lido na imagem: não dá para conferir com a história, então
    são mantidos, mas sempre exibidos com a fonte ("Tela N").
    """
    clean = []
    for factor in factors if isinstance(factors, list) else []:
        if not isinstance(factor, dict):
            continue
        description = factor.get("descricao")
        if not isinstance(description, str) or not description.strip():
            continue
        tipo = factor.get("tipo") if factor.get("tipo") in FACTOR_TYPES else "indicio"
        source = normalize_source(factor.get("fonte"), screen_count)
        snippet = factor.get("trecho") if isinstance(factor.get("trecho"), str) else ""
        snippet = snippet.strip()[:MAX_SNIPPET * 2]
        if snippet and not source.startswith("Tela") and not snippet_in_story(snippet, story):
            snippet = ""
            if tipo == "fato":
                tipo = "indicio"
        clean.append({"descricao": description.strip()[:200], "tipo": tipo, "trecho": snippet, "fonte": source})
    clean.sort(key=lambda factor: FACTOR_TYPES.index(factor["tipo"]))
    return clean[:MAX_FACTORS]


# ---------------------------------------------------------------------------
# Textos
# ---------------------------------------------------------------------------

def build_local_justification(category, engine, factors):
    if engine["no_evidence"]:
        if factors:
            return WEAK_EVIDENCE[category]
        return NO_EVIDENCE[category]
    return JUSTIFICATIONS[category][engine["size"]]


def _join(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " e " + names[-1]


def build_summary(sizes, values, total, no_evidence):
    percents = distribution(values)
    mains = main_dimensions(values)

    if len(mains) == len(CATEGORIES):
        text = "A complexidade está distribuída igualmente entre as três dimensões."
    elif len(mains) == 1:
        main = mains[0]
        text = (
            f"A maior parte da complexidade está em {LABELS[main]} ({percents[main]}%), "
            f"classificada como {sizes[main]} — {LEVELS[sizes[main]]}."
        )
    else:
        names = [f"{LABELS[category]} ({percents[category]}%)" for category in mains]
        text = f"A complexidade está dividida entre {_join(names)}, cada uma classificada como {sizes[mains[0]]} — {LEVELS[sizes[mains[0]]]}."

    missing = [NO_EVIDENCE_TOPIC[category] for category in CATEGORIES if no_evidence.get(category)]
    if missing:
        text += f" Faltam informações sobre {_join(missing)}; " + (
            "essa dimensão foi classificada" if len(missing) == 1 else "essas dimensões foram classificadas"
        ) + " no nível mínimo."

    return {"total": total, "main_dimensions": mains, "distribution": percents, "text": text}


# ---------------------------------------------------------------------------
# Montagem final
# ---------------------------------------------------------------------------

SCREEN_KIND_LABELS = {
    "nova": "Tela nova",
    "alteracao": "Alteração em tela existente",
    "contexto": "Apenas contexto",
    "indefinida": "Não identificado",
}
CONFIDENCE_LABELS = {"alta": "alta", "media": "média", "baixa": "baixa"}


def build_human_review(mode, images_info, visual):
    """Itens que pedem validação humana, em ordem de importância."""
    items = []
    if mode == "textual" and images_info.get("ignored"):
        count = images_info["ignored"]
        items.append(
            f"Análise somente textual: {'a imagem anexada não foi analisada' if count == 1 else f'as {count} imagens anexadas não foram analisadas'}."
        )
    if mode != "multimodal" or not visual:
        return items
    for screen in visual["screens"]:
        if screen["status"] != "analisada":
            items.append(f"A Tela {screen['index']} não foi analisada pela IA. Confira essa tela manualmente.")
    if visual["confidence"] == "baixa":
        items.append("A IA indicou confiança baixa nesta classificação. Revise as justificativas antes de usar a estimativa.")
    items.extend(f"Divergência: {text}" for text in visual["divergences"])
    items.extend(visual["human_notes"])
    return items


def build_visual_section(visual):
    if not visual:
        return None
    analyzed = [screen for screen in visual["screens"] if screen["status"] == "analisada"]
    contribution = visual["contribution"] or (
        "As imagens foram analisadas, mas a IA não descreveu como elas influenciaram a classificação."
        if analyzed else "Nenhuma imagem foi analisada; a classificação considerou apenas o texto."
    )
    screens = []
    for screen in visual["screens"]:
        screens.append({**screen, "kind_label": SCREEN_KIND_LABELS[screen["kind"]]})
    return {
        "contribution": contribution,
        "interface_elements": visual["interface_elements"],
        "screens": screens,
        "divergences": visual["divergences"],
        "confidence": visual["confidence"],
        "confidence_label": CONFIDENCE_LABELS[visual["confidence"]],
    }


# ---------------------------------------------------------------------------
# Modo local com telas revisadas pelo usuário
# ---------------------------------------------------------------------------

LOCAL_ELEMENT_LABELS = {
    "input": ("campo", "campos"), "button": ("botão", "botões"), "checkbox": ("caixa de seleção", "caixas de seleção"),
    "table": ("tabela", "tabelas"), "list": ("lista", "listas"), "card": ("card", "cards"), "modal": ("modal", "modais"),
    "message": ("mensagem", "mensagens"), "link": ("link", "links"), "other": ("outro elemento", "outros elementos"),
}
LOCAL_KIND_LABELS = {"nova": "Tela nova", "alteracao": "Alteração em tela existente", "contexto": "Apenas contexto"}
LOCAL_LIMITATIONS = [
    "A análise local sugere elementos a partir do desenho e do texto das telas; só os elementos confirmados por você entram no cálculo.",
    "Imagens só influenciam Elementos de interface. Regras de negócio e integrações vistas nas telas aparecem como indícios, sem alterar o tamanho.",
    "Comportamentos dinâmicos não são deduzidos das imagens; só contam quando marcados por você.",
]


def _screens_label(indexes):
    indexes = sorted(indexes)
    return f"Tela {indexes[0]}" if len(indexes) == 1 else "Telas " + _join([str(i) for i in indexes])


def _count_phrase(counts):
    parts = [f"{count} {LOCAL_ELEMENT_LABELS[kind][count != 1]}" for kind, count in sorted(counts.items(), key=lambda item: -item[1])]
    return _join(parts) if parts else ""


def local_visual_factors(category, interface_engine, review):
    """Fatores vindos das telas confirmadas. Fonte "Tela N"; tipo "fato" = confirmado pelo usuário."""
    data = interface_engine.get("visual") or {}
    factors = []
    if category == "interface_elements" and data:
        confirmed = data["confirmed"]
        if confirmed:
            screens = {index for element in confirmed for index in element["screens"]}
            factors.append({"descricao": f"Confirmados nas telas: {_count_phrase(data['visual_counts'])}",
                            "tipo": "fato", "trecho": "", "fonte": _screens_label(screens)})
        if data["new_screens"]:
            factors.append({"descricao": "Tela nova confirmada pelo usuário", "tipo": "fato", "trecho": "",
                            "fonte": _screens_label(data["new_screens"])})
        dynamic = [element for element in confirmed if element["dynamic"]]
        if dynamic:
            names = ", ".join(element["label"] or LOCAL_ELEMENT_LABELS[element["type"]][0] for element in dynamic[:3])
            factors.append({"descricao": f"Marcado como dinâmico pelo usuário: {names}", "tipo": "fato", "trecho": "",
                            "fonte": _screens_label({i for element in dynamic for i in element["screens"]})})
    if category == "business_rules":
        for screen in review["screens"]:
            if screen["kind"] == "contexto":
                continue
            required = [element["label"] for element in screen["elements"]
                        if element["include"] and any("obrigat" in hint for hint in element["hints"])]
            if required:
                factors.append({"descricao": f"Possível campo obrigatório: {', '.join(required[:3])} (não altera o tamanho)",
                                "tipo": "indicio", "trecho": "", "fonte": f"Tela {screen['index']}"})
    if category == "boundaries":
        for hint, screens in grouped_hints(review).items():
            factors.append({"descricao": hint, "tipo": "indicio", "trecho": "", "fonte": _screens_label(screens)})
    return factors


def grouped_hints(review):
    """Indícios das telas (fora de telas de contexto), sem repetição: {texto: [telas]}."""
    grouped = {}
    for screen in review["screens"]:
        if screen["kind"] == "contexto":
            continue
        for hint in screen["hints"]:
            grouped.setdefault(hint, []).append(screen["index"])
    return grouped


def build_local_visual_section(review, interface_engine):
    data = interface_engine["visual"]
    before, after = data["story_size"], interface_engine["size"]
    scoped = [s for s in review["screens"] if s["kind"] != "contexto"]
    included = sum(1 for s in scoped for e in s["elements"] if e["include"])
    discarded = sum(1 for s in scoped for e in s["elements"] if not e["include"])
    context = sum(len(s["elements"]) for s in review["screens"] if s["kind"] == "contexto")
    if after != before:
        contribution = f"Os elementos confirmados nas telas mudaram Elementos de interface de {before} para {after}."
    else:
        contribution = f"Os elementos confirmados nas telas não mudaram o tamanho de Elementos de interface ({after})."
    contribution += f" Você confirmou {included} e descartou {discarded} elemento(s)"
    contribution += f"; {context} em telas de contexto não contam" if context else ""
    contribution += ". Repetidos entre telas e já citados no texto contam uma vez."

    screens = []
    for screen in review["screens"]:
        screens.append({
            "index": screen["index"],
            "status": screen["status"],
            "kind": screen["kind"],
            "kind_label": LOCAL_KIND_LABELS[screen["kind"]],
            "summary": f"{sum(e['include'] for e in screen['elements'])} elemento(s) confirmado(s), "
                       f"{sum(not e['include'] for e in screen['elements'])} descartado(s)."
                       + (" Tela marcada como contexto: não entra no cálculo." if screen["kind"] == "contexto" else ""),
            "elements": [{
                "name": f"{LOCAL_ELEMENT_LABELS[e['type']][0].capitalize()}" + (f": {e['label']}" if e["label"] else ""),
                "dimension": "interface_elements",
                "type": "fato",
                "in_scope": e["include"] and screen["kind"] != "contexto",
                "status": "confirmado" if e["include"] else "descartado",
                "dynamic": e["dynamic"],
            } for e in screen["elements"]],
            "notes": " ".join(screen["limitations"]),
        })
    return {
        "contribution": contribution,
        "interface_elements": [{
            "name": f"{LOCAL_ELEMENT_LABELS[e['type']][0].capitalize()}" + (f": {e['label']}" if e["label"] else ""),
            "screens": e["screens"], "in_scope": True,
        } for e in data["confirmed"]][:12],
        "screens": screens,
        "divergences": [],
        "confidence": "revisado",
        "confidence_label": "não se aplica — elementos revisados por você",
        "limitations": LOCAL_LIMITATIONS,
    }


def build_local_human_review(review):
    items = []
    for screen in review["screens"]:
        if screen["status"] != "analisada":
            items.append(f"A Tela {screen['index']} não pôde ser analisada localmente. Confira essa tela manualmente.")
    for hint, screens in grouped_hints(review).items():
        items.append(f"{_screens_label(screens)}: {hint}")
    return items


# Sugestão de quebra: a escala para em XL, então acima destes valores a história deixa de caber
# numa entrega. Não altera tamanhos nem pontos; só gera o aviso exibido em popup.
SPLIT_MIN_XL_DIMENSIONS = 2
SPLIT_LIMITS = {
    # categoria: (chave do indicador, valor mínimo, texto, como quebrar)
    "business_rules": ("decision", 12, "{value} sinais de decisão (XL a partir de 6)",
                       "separe regras ou fluxos alternativos em histórias próprias"),
    "interface_elements": ("element", 21, "{value} elementos de interface (XL acima de 10)",
                           "divida por tela ou por bloco da tela"),
    "boundaries": ("systems", 5, "{value} sistemas externos distintos (XL a partir de 3)",
                   "faça uma história por integração"),
}


def _indicator(engine, key):
    for item in engine.get("indicators", []):
        if item["key"] == key and isinstance(item["value"], int):
            return item["value"]
    return 0


def build_split_suggestion(sizes, source, engine_output):
    """Indica se a história deveria ser quebrada: {recommended, reasons, how}."""
    reasons, how = [], []
    xl = [category for category in CATEGORIES if sizes[category] == "XL"]
    if source == "local":
        for category in xl:
            key, minimum, text, tip = SPLIT_LIMITS[category]
            value = _indicator(engine_output[category], key)
            if value >= minimum:
                reasons.append(f"{LABELS[category]}: {text.format(value=value)}.")
                how.append(f"{LABELS[category]}: {tip}.")
    if len(xl) >= SPLIT_MIN_XL_DIMENSIONS:
        reasons.insert(0, f"{len(xl)} dimensões no tamanho máximo (XL): {_join([LABELS[c] for c in xl])}.")
        for category in xl:
            tip = f"{LABELS[category]}: {SPLIT_LIMITS[category][3]}."
            if tip not in how:
                how.append(tip)
    return {"recommended": bool(reasons), "reasons": reasons, "how": how}


def build_analysis(story, sizes, values, total, criteria, source, engine_output, model=None,
                   mode="textual", images_info=None, visual=None, review=None):
    """Monta o objeto `analysis` da resposta.

    engine_output:
      - source "local": resultado de local_classifier.analyze_locally
      - source "ia": {categoria: {"tamanho", "justificativa", "fatores"}} validado
    mode: "textual" ou "multimodal"; visual: saída de multimodal.validate_visual (só multimodal).
    """
    images_info = images_info or {"attached": 0, "analyzed": 0, "ignored": 0}
    screen_count = len(visual["screens"]) if (mode == "multimodal" and visual) else 0
    dimensions = {}
    no_evidence = {}
    for category in CATEGORIES:
        engine = engine_output[category]
        if source == "local":
            factors = [{**factor, "fonte": ""} for factor in build_local_factors(category, engine, engine_output["story"])]
            if review is not None:
                interface_engine = engine_output["interface_elements"]
                if interface_engine["visual"]["new_screens"]:
                    factors = [f for f in factors if not f["descricao"].startswith("Sem menção a tela nova")]
                factors = (local_visual_factors(category, interface_engine, review) + factors)[:MAX_FACTORS]
            justification = build_local_justification(category, engine, factors)
            if review is not None and category == "interface_elements" and engine["visual"]["confirmed"]:
                justification += " Considera os elementos confirmados nas telas."
            missing = engine["no_evidence"]
            technical = {
                "engine": "local",
                "engine_label": "Motor local por regras e palavras-chave",
                "keywords": sorted({term for group in engine["signals"].values() for term in group["terms"]}),
                "indicators": engine["indicators"],
                "rule": engine["rule"],
                "evidence": [factor["trecho"] for factor in factors if factor["trecho"]],
                "justification": engine["technical_justification"],
            }
        else:
            factors = sanitize_ai_factors(engine.get("fatores"), story, screen_count)
            justification = engine["justificativa"]
            missing = False
            technical = {
                "engine": "ia",
                "engine_label": (f"IA ({model})" if model else "IA") + (" — texto e imagens" if mode == "multimodal" else ""),
                "keywords": [],
                "indicators": [],
                "rule": "",
                "evidence": [factor["trecho"] for factor in factors if factor["trecho"]],
                "justification": engine["justificativa"],
            }
        no_evidence[category] = missing
        dimensions[category] = {
            "label": LABELS[category],
            "size": sizes[category],
            "points": values[category],
            "level": LEVELS[sizes[category]],
            "justification": justification,
            "factors": factors,
            "criterion": display_criterion(category, sizes[category], criteria[category]),
            "no_evidence": missing,
            "technical": technical,
        }

    return {
        "mode": mode,
        "images": images_info,
        "summary": build_summary(sizes, values, total, no_evidence),
        "dimensions": dimensions,
        "visual": (build_visual_section(visual) if mode == "multimodal"
                   else build_local_visual_section(review, engine_output["interface_elements"]) if mode == "local_visual"
                   else None),
        "human_review": build_local_human_review(review) if mode == "local_visual" else build_human_review(mode, images_info, visual),
        "split_suggestion": build_split_suggestion(sizes, source, engine_output),
    }


# Objetivo da história: resumo curto e determinístico da descrição (não usa IA e não muda o cálculo).
OBJECTIVE_MAX_CHARS = 220
_USER_STORY = re.compile(
    r"\bcomo\s+(?:(?:um|uma|o|a)\s+)?(?P<persona>[^,.;:\n]{2,60}?)\s*,?\s+(?:eu\s+)?"
    r"(?P<verb>quero|gostaria\s+de|preciso(?:\s+de)?|desejo|posso)\s+(?P<action>[^\n]+)",
    re.IGNORECASE,
)
# "para" só indica benefício seguido de verbo no infinitivo ("para agilizar"); "para o diretor" não é benefício.
_BENEFIT = re.compile(
    r"[,;]?\s+(?:(?:para\s+que|a\s+fim\s+de|de\s+modo\s+que)\s+(?P<clause>.+)|para\s+(?P<verb>\w+(?:ar|er|ir|or)\b.*))$",
    re.IGNORECASE,
)
_NOUN_START = re.compile(r"^(?:um|uma|uns|umas|o|a|os|as|novo|nova|novos|novas)\b", re.IGNORECASE)


def _first_sentence(text):
    match = re.match(r"(.+?[.!?])(?:\s|$)", text.strip())
    return (match.group(1) if match else text.strip()).rstrip(" :;,")


def _shorten(text, limit=OBJECTIVE_MAX_CHARS):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:")
    return cut + "…"


def _sentence_case(text):
    return text[:1].upper() + text[1:]


def _distinct(terms):
    """Remove termos repetidos ignorando acentos e maiúsculas ("valida"/"válida")."""
    seen, result = set(), []
    for term in terms:
        key = "".join(c for c in unicodedata.normalize("NFKD", term.lower()) if not unicodedata.combining(c))
        if key not in seen:
            seen.add(key)
            result.append(term)
    return result


def _scope(engine):
    story = engine["story"]
    parts = []
    rules = engine["business_rules"]
    if not rules["no_evidence"]:
        terms = _distinct(_original_terms(story, rules["signals"].get("formula", {}).get("matches", []), limit=6))[:3]
        decisions = "decision" in rules["signals"]
        detail = ", ".join(terms + (["decisões condicionais"] if decisions else []))
        parts.append("regras de negócio" + (f" ({detail})" if detail else ""))
    interface = engine["interface_elements"]
    if not interface["no_evidence"]:
        matches = [m for key in ("screen", "element") for m in interface["signals"].get(key, {}).get("matches", [])]
        terms = _distinct(_original_terms(story, matches, limit=6))[:3]
        parts.append("interface" + (f" ({', '.join(terms)})" if terms else ""))
    boundaries = engine["boundaries"]
    if not boundaries["no_evidence"]:
        systems = boundaries.get("systems") or []
        if systems:
            parts.append(f"integração com {_join(systems)}")
        elif "remote" in boundaries["signals"]:
            parts.append("integração com serviço externo")
        elif "device" in boundaries["signals"]:
            devices = _original_terms(story, boundaries["signals"]["device"]["matches"], limit=2)
            parts.append("dispositivo físico" + (f" ({', '.join(devices)})" if devices else ""))
    return parts


# Modelo de história com seções: o objetivo é o trecho entre "Informações principais" e "1. Contexto".
OBJECTIVE_SECTION_MAX_CHARS = 3000
_SECTION_START = re.compile(r"^[ \t#*>-]*informacoes principais[ \t*]*:?[ \t*]*", re.MULTILINE)
_SECTION_END = re.compile(r"^[ \t#*>-]*1[ \t]*[.)\-–—:]?[ \t]*contexto\b", re.MULTILINE)


def _fold(text):
    """Minúsculas sem acento, 1 caractere por caractere (as posições valem para o texto original)."""
    folded = []
    for character in text:
        decomposed = unicodedata.normalize("NFKD", character.lower())
        folded.append("".join(c for c in decomposed if not unicodedata.combining(c))[:1] or character)
    return "".join(folded)


def objective_section(story):
    """Texto entre os títulos "Informações principais" e "1. Contexto", ou None se não houver os dois."""
    folded = _fold(story)
    start = _SECTION_START.search(folded)
    if not start:
        return None
    end = _SECTION_END.search(folded, start.end())
    if not end:
        return None
    lines = [line.strip() for line in story[start.end():end.start()].strip().splitlines()]
    section = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    if not section:
        return None
    if len(section) > OBJECTIVE_SECTION_MAX_CHARS:
        section = section[:OBJECTIVE_SECTION_MAX_CHARS].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return section


def build_objective(engine):
    """{text, kind, persona, benefit, scope, source} a partir da história (saída de analyze_locally)."""
    story = engine["story"].strip()
    section = objective_section(story)
    if section:
        return {
            "text": section,
            "kind": "secao",
            "persona": None,
            "benefit": None,
            "scope": [],
            "source": "Trecho da descrição entre “Informações principais” e “1. Contexto”.",
        }
    persona = benefit = None
    match = _USER_STORY.search(story)
    if match:
        persona = _sentence_case(match.group("persona").strip())
        action = _first_sentence(match.group("action"))
        found = _BENEFIT.search(action)
        if found:
            benefit = found.group(0).strip(" ,;").rstrip(".!?")  # mantém "para…"/"para que…"
            action = action[:found.start()]
        action = action.strip().rstrip(".!?,;:")
        text = ("Entregar " + action) if _NOUN_START.match(action) else _sentence_case(action)
        source = "Interpretado do formato “Como…, quero…” da descrição."
    else:
        first_line = next((line for line in story.splitlines() if line.strip()), story)
        text = _sentence_case(_first_sentence(first_line).rstrip(".!?"))
        source = "Baseado na primeira frase da descrição (sem o formato “Como…, quero…”)."
    return {
        "text": _shorten(text.rstrip(".!?")) + ".",
        "kind": "interpretado",
        "persona": _shorten(persona, 80) if persona else None,
        "benefit": _shorten(_sentence_case(benefit), 160) if benefit else None,
        "scope": _scope(engine),
        "source": source,
    }

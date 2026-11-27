"""Classificação BCP local, por regras e palavras-chave, sem chamar nenhuma IA.

Analisa a descrição da história e escolhe um tamanho (XS a XL) por dimensão seguindo
os critérios de CRITERIA em app.py. É uma heurística: menos precisa que a IA, mas
funciona sem internet e sem chave de API.

`analyze_locally` devolve, além do tamanho, os sinais encontrados (com posição no texto
original) para que `explanation.py` gere justificativas em linguagem natural.
Os limiares e padrões que decidem o tamanho NÃO devem mudar sem aprovação
(ver tests/test_local_classifier.py::BASELINE).
"""

import re
import unicodedata

FACT = "fato"
HINT = "indicio"

# Cada padrão é (regex, força). A regex é aplicada ao texto em minúsculas e sem acentos.
# A força só afeta a apresentação (fato x indício), nunca o tamanho.
DECISION_PATTERNS = [
    (r"\bcaso\b", FACT), (r"\bsenao\b", FACT), (r"\bquando\b", HINT), (r"\bdependendo\b", FACT),
    (r"\bexceto\b", FACT), (r"\bsalvo\b", HINT),
    (r"\bse (?:o|a|os|as|houver|for|nao|estiver|tiver|existir|ja)\b", FACT), (r"\bcondic\w*", FACT),
    (r"\bregras?\b", HINT), (r"\baprov\w*", HINT), (r"\breprov\w*", HINT), (r"\brejeit\w*", HINT),
    (r"\bbloque\w*", HINT), (r"\bpermit\w*", HINT), (r"\bimpedi\w*", HINT), (r"\blimite\w*", HINT),
    (r"\bexcec\w*", HINT), (r"\bprioridade\w*", HINT), (r"\belegiv\w*", FACT),
]
STEP_PATTERNS = [
    (r"\betapas?\b", FACT), (r"\bpassos?\b", FACT), (r"\bfases?\b", FACT), (r"\bfluxos?\b", FACT),
    (r"\bworkflow\w*", FACT), (r"\bprocesso\w*", HINT), (r"\bem seguida\b", FACT), (r"\bdepois\b", HINT),
    (r"\bapos\b", HINT), (r"\bentao\b", HINT), (r"\bpor fim\b", FACT), (r"\bfinalmente\b", HINT),
    (r"\bprimeiro\b", HINT), (r"\bsegundo passo\b", FACT), (r"\benvia\w* para\b", HINT),
    (r"\bencaminh\w*", HINT), (r"\bnotific\w*", HINT),
]
FORMULA_PATTERNS = [
    (r"\bvalid\w*", FACT), (r"\bcalcul\w*", FACT), (r"\bformula\w*", FACT), (r"\bobrigatori\w*", FACT),
    (r"\bformato\w*", HINT), (r"\bpercentua\w*", FACT), (r"\bdescontos?\b", HINT), (r"\bsoma\w*", HINT),
    (r"\btotal\w*", HINT), (r"\bjuros\b", FACT), (r"\btaxas?\b", HINT),
]
# Grupos apenas descritivos: listados como fatores, sem efeito no tamanho.
EXCEPTION_PATTERNS = [
    (r"\bmensage(?:m|ns) de erro\b", FACT), (r"\btratamento de erro\w*", FACT), (r"\berros?\b", HINT),
    (r"\bfalha\w*", HINT), (r"\bindisponiv\w*", FACT), (r"\btimeout\b", FACT), (r"\binvalid\w*", HINT),
]
ALTERNATIVE_FLOW_PATTERNS = [
    (r"\bcaso contrario\b", FACT), (r"\bdo contrario\b", FACT), (r"\bsenao\b", FACT),
    (r"\bfluxos? alternativ\w*", FACT), (r"\bou entao\b", HINT),
]

UI_ELEMENT_PATTERNS = [
    (r"\bcampos?\b", FACT), (r"\bbot(?:ao|oes)\b", FACT), (r"\blistas?\b", FACT), (r"\btabelas?\b", FACT),
    (r"\bfiltros?\b", FACT), (r"\bgraficos?\b", FACT), (r"\bformularios?\b", FACT), (r"\bcombos?\b", FACT),
    (r"\bcheckbox\w*", FACT), (r"\bmenus?\b", FACT), (r"\babas?\b", FACT), (r"\bmoda(?:l|is)\b", FACT),
    (r"\bpopup\w*", FACT), (r"\bcards?\b", FACT), (r"\bupload\w*", FACT), (r"\bicones?\b", FACT),
    (r"\bcolunas?\b", FACT), (r"\bselect\w*", FACT), (r"\bdropdown\w*", FACT), (r"\bcalendarios?\b", FACT),
    (r"\blinks?\b", FACT), (r"\bmensage(?:m|ns) de (?:erro|alerta|sucesso)\b", FACT), (r"\bpaginac\w*", FACT),
    (r"\bimage(?:m|ns)\b", FACT),
]
UI_SCREEN_PATTERNS = [
    (r"\btelas?\b", FACT), (r"\bpaginas?\b", FACT), (r"\binterface\w*", FACT), (r"\bdashboards?\b", FACT),
    (r"\bpainel\b", FACT), (r"\bportal\b", FACT),
]
UI_NEW_CONTEXT_PATTERNS = [
    (r"\bnov[ao]s? (?:tela|pagina|formulario|aba|modal|dashboard|painel|portal|area|modulo|menu)\w*", FACT),
    (r"\bcriar (?:uma |um )?(?:tela|pagina|formulario|dashboard|painel|area|modulo)\w*", FACT),
]
UI_DYNAMIC_PATTERNS = [
    (r"\bdinamic\w*", FACT), (r"\btempo real\b", FACT), (r"\batualiza\w* automatic\w*", FACT),
    (r"\barrast\w*", FACT), (r"\bautocomplet\w*", FACT), (r"\bgraficos?\b", HINT), (r"\bfiltr\w*", HINT),
    (r"\bordena\w*", HINT), (r"\bconforme\b", HINT), (r"\bexib\w* (?:quando|somente|apenas)\b", FACT),
    (r"\bmostr\w* (?:quando|somente|apenas)\b", FACT), (r"\bcondicional\w*", HINT), (r"\binterativ\w*", FACT),
    (r"\bpaginac\w*", HINT),
]

DEVICE_PATTERNS = [
    (r"\bimpressora\w*", FACT), (r"\bleitor\w*", FACT), (r"\bcodigo de barras\b", FACT), (r"\bqr ?code\b", FACT),
    (r"\bcamera\w*", FACT), (r"\bsensor\w*", FACT), (r"\bbluetooth\b", FACT), (r"\bnfc\b", FACT),
    (r"\bbiometri\w*", FACT), (r"\bbalanca\w*", FACT), (r"\bcatraca\w*", FACT), (r"\bdispositivo\w*", HINT),
    (r"\bmaquininha\w*", FACT), (r"\bgps\b", FACT), (r"\bscanner\w*", FACT), (r"\brfid\b", FACT),
    (r"\btotem\w*", FACT),
]
REMOTE_PATTERNS = [
    (r"\bapis?\b", FACT), (r"\bintegr\w*", FACT), (r"\bservico\w* (?:externo|remoto|de terceiro)\w*", FACT),
    (r"\bweb ?services?\b", FACT), (r"\bsistemas? (?:externo|legado|parceiro|terceiro)\w*", FACT),
    (r"\bbanco(?! de dados)\b", HINT), (r"\bpix\b", FACT), (r"\bgateway\w*", FACT), (r"\bsap\b", FACT),
    (r"\berp\b", FACT), (r"\bcrm\b", FACT), (r"\bterceiros?\b", HINT), (r"\bparceiros?\b", HINT),
    (r"\breceita federal\b", FACT), (r"\bcorreios\b", FACT), (r"\bserasa\b", FACT), (r"\bwebhooks?\b", FACT),
    (r"\bmicrosservic\w*", FACT), (r"\bendpoints?\b", FACT), (r"\brest\b", HINT), (r"\bsoap\b", FACT),
    (r"\bmensageria\b", FACT), (r"\bfilas?\b", HINT), (r"\bkafka\b", FACT),
]
# Sistemas remotos nomeados; termos do mesmo grupo contam como um só sistema (ex.: PIX e banco).
NAMED_SYSTEMS = {
    "Pagamento (PIX/banco)": [r"\bpix\b", r"\bbanco(?! de dados)\b", r"\bgateway\w*", r"\bcart(?:ao|oes) de credito\b"],
    "SAP": [r"\bsap\b"],
    "ERP": [r"\berp\b"],
    "CRM": [r"\bcrm\b"],
    "Serasa": [r"\bserasa\b"],
    "Correios": [r"\bcorreios\b"],
    "Receita Federal": [r"\breceita federal\b"],
    "Mensageria": [r"\bmensageria\b", r"\bfilas?\b", r"\bkafka\b"],
    "Webhook": [r"\bwebhooks?\b"],
}
EPHEMERAL_PATTERNS = [
    (r"\bconsult\w*", HINT), (r"\bpagament\w*", FACT), (r"\bpaga\w*", HINT), (r"\bautoriza\w*", FACT),
    (r"\btransac\w*", FACT), (r"\bcallbacks?\b", FACT), (r"\bwebhooks?\b", FACT), (r"\bassincron\w*", HINT),
    (r"\bretorno\w*", HINT), (r"\btokens?\b", FACT), (r"\bautentica\w*", HINT), (r"\boauth\b", FACT),
    (r"\bstatus\b", HINT), (r"\bconfirma\w*", HINT), (r"\bpix\b", HINT),
]

SIZES = ("XS", "S", "M", "L", "XL")


def _normalize(story):
    """Minúsculas e sem acentos, preservando 1 caractere por caractere do texto original.

    Assim um índice no texto normalizado aponta para a mesma posição em `story`.
    """
    characters = []
    for character in story:
        decomposed = unicodedata.normalize("NFKD", character.lower())
        stripped = "".join(part for part in decomposed if not unicodedata.combining(part))
        characters.append(stripped[:1] or character)
    return "".join(characters)


def _scan(text, patterns):
    """Retorna {count, terms, matches} para uma lista de (regex, força)."""
    matches = []
    terms = []
    for pattern, strength in patterns:
        for match in re.finditer(pattern, text):
            matches.append({"term": match.group(0), "start": match.start(), "end": match.end(), "strength": strength})
            if match.group(0) not in terms:
                terms.append(match.group(0))
    matches.sort(key=lambda item: item["start"])
    return {"count": len(matches), "terms": terms, "matches": matches}


def _list_items(story):
    return [
        {"term": match.group(0).strip(), "start": match.start(), "end": match.end(), "strength": FACT}
        for match in re.finditer(r"^\s*(?:\d+[.)]|[-*•])\s+", story, flags=re.MULTILINE)
    ]


def _terms(found, limit=6):
    shown = ", ".join(f"“{term}”" for term in found[:limit])
    return shown + ("…" if len(found) > limit else "")


def _only_present(signals):
    return {name: group for name, group in signals.items() if group["count"]}


def _business_rules(text, story):
    decision = _scan(text, DECISION_PATTERNS)
    step = _scan(text, STEP_PATTERNS)
    list_items = _list_items(story)
    step["matches"] = sorted(step["matches"] + list_items, key=lambda item: item["start"])
    step["count"] += len(list_items)
    formula = _scan(text, FORMULA_PATTERNS)
    decisions, steps = decision["count"], step["count"]

    if decisions >= 6 and steps >= 4:
        size, rule = "XL", "sinais de decisão ≥ 6 e sinais de etapa ≥ 4 → XL"
    elif decisions >= 3 or steps >= 4:
        size, rule = "L", "sinais de decisão ≥ 3 ou sinais de etapa ≥ 4 → L"
    elif decisions >= 1:
        size, rule = "M", "sinais de decisão entre 1 e 2 → M"
    elif steps >= 1:
        size, rule = "S", "sinais de etapa sem sinais de decisão → S"
    else:
        size, rule = "XS", "sem sinais de decisão ou etapa → XS"

    evidence = []
    if decision["terms"]:
        evidence.append(f"{decisions} indício(s) de ponto de decisão ({_terms(decision['terms'])})")
    if steps:
        evidence.append(f"{steps} indício(s) de etapas do processo" + (f" ({_terms(step['terms'])})" if step["terms"] else ""))
    if formula["terms"]:
        evidence.append(f"cálculos/validações ({_terms(formula['terms'])})")
    if evidence:
        technical = "Encontrado: " + "; ".join(evidence) + "."
    else:
        technical = "Nenhuma regra, etapa ou decisão explícita encontrada na descrição; considerado o nível mínimo."

    signals = {
        "decision": decision,
        "step": step,
        "formula": formula,
        "exception": _scan(text, EXCEPTION_PATTERNS),
        "alternative_flow": _scan(text, ALTERNATIVE_FLOW_PATTERNS),
    }
    return {
        "size": size,
        "rule": rule,
        "indicators": [
            {"key": "decision", "name": "Sinais de decisão", "value": decisions},
            {"key": "step", "name": "Sinais de etapa (inclui itens de lista)", "value": steps},
        ],
        "signals": _only_present(signals),
        "no_evidence": not (decisions or steps or formula["count"]),
        "technical_justification": technical,
    }


def _interface(text):
    element = _scan(text, UI_ELEMENT_PATTERNS)
    screen = _scan(text, UI_SCREEN_PATTERNS)
    new_context = _scan(text, UI_NEW_CONTEXT_PATTERNS)
    dynamic = _scan(text, UI_DYNAMIC_PATTERNS)
    elements, dynamics = element["count"], dynamic["count"]

    signals = _only_present({"element": element, "screen": screen, "new_context": new_context, "dynamic": dynamic})
    indicators = [
        {"key": "element", "name": "Elementos de interface citados", "value": elements},
        {"key": "dynamic", "name": "Sinais de comportamento dinâmico", "value": dynamics},
        {"key": "new_context", "name": "Indica nova tela/contexto", "value": "sim" if new_context["count"] else "não"},
    ]

    # Dados brutos usados por visual.merge.apply_review para combinar texto e telas confirmadas.
    story_counts = {
        "by_type": interface_counts_by_type(text),
        "dynamics": dynamics,
        "new_context": bool(new_context["count"]),
        "has_screen": bool(screen["count"]),
    }

    decision = decide_interface(elements, dynamics, bool(new_context["count"]), bool(elements or screen["count"] or new_context["count"]))
    if decision is None:
        return {
            "size": "XS",
            "rule": "nenhuma tela ou elemento citado → XS",
            "indicators": indicators,
            "signals": signals,
            "no_evidence": True,
            "technical_justification": "Nenhuma tela ou elemento de interface citado na descrição; considerado o nível mínimo.",
            "story_counts": story_counts,
        }
    size, rule = decision

    evidence = []
    if element["terms"]:
        evidence.append(f"{elements} elemento(s) de interface ({_terms(element['terms'])})")
    if screen["terms"]:
        evidence.append(f"telas citadas ({_terms(screen['terms'])})")
    evidence.append(
        f"novo contexto ({_terms(new_context['terms'])})" if new_context["terms"] else "sem indício de novo contexto (tela existente)"
    )
    evidence.append(f"comportamento dinâmico ({_terms(dynamic['terms'])})" if dynamic["terms"] else "elementos estáticos")
    return {
        "size": size,
        "rule": rule,
        "indicators": indicators,
        "signals": signals,
        "no_evidence": False,
        "technical_justification": "Encontrado: " + "; ".join(evidence) + ".",
        "story_counts": story_counts,
    }


def decide_interface(elements, dynamics, new_context, has_evidence):
    """Regra única de Elementos de interface: (tamanho, regra) ou None quando não há evidência."""
    if not has_evidence:
        return None
    if elements > 10 or (dynamics >= 3 and elements > 5):
        return "XL", "elementos > 10, ou sinais dinâmicos ≥ 3 com elementos > 5 → XL"
    if elements > 5 or dynamics >= 3:
        return "L", "elementos > 5 ou sinais dinâmicos ≥ 3 → L"
    if dynamics:
        return "M", "algum sinal dinâmico → M"
    if new_context:
        return "S", "elementos estáticos em nova tela/contexto → S"
    return "XS", "elementos estáticos em tela existente → XS"


# Tipo de elemento de cada padrão de UI_ELEMENT_PATTERNS (mesma ordem). A soma por tipo é igual à
# contagem total usada na regra, então o resultado só com texto não muda.
UI_ELEMENT_TYPE_BY_PATTERN = {
    r"\bcampos?\b": "input", r"\bbot(?:ao|oes)\b": "button", r"\blistas?\b": "list", r"\btabelas?\b": "table",
    r"\bfiltros?\b": "input", r"\bgraficos?\b": "other", r"\bformularios?\b": "other", r"\bcombos?\b": "input",
    r"\bcheckbox\w*": "checkbox", r"\bmenus?\b": "other", r"\babas?\b": "other", r"\bmoda(?:l|is)\b": "modal",
    r"\bpopup\w*": "modal", r"\bcards?\b": "card", r"\bupload\w*": "input", r"\bicones?\b": "other",
    r"\bcolunas?\b": "other", r"\bselect\w*": "input", r"\bdropdown\w*": "input", r"\bcalendarios?\b": "input",
    r"\blinks?\b": "link", r"\bmensage(?:m|ns) de (?:erro|alerta|sucesso)\b": "message", r"\bpaginac\w*": "other",
    r"\bimage(?:m|ns)\b": "other",
}


def interface_counts_by_type(text):
    counts = {}
    for pattern, _strength in UI_ELEMENT_PATTERNS:
        hits = len(re.findall(pattern, text))
        if hits:
            kind = UI_ELEMENT_TYPE_BY_PATTERN[pattern]
            counts[kind] = counts.get(kind, 0) + hits
    return counts


def _boundaries(text):
    device = _scan(text, DEVICE_PATTERNS)
    remote = _scan(text, REMOTE_PATTERNS)
    ephemeral = _scan(text, EPHEMERAL_PATTERNS)
    systems = [name for name, patterns in NAMED_SYSTEMS.items() if any(re.search(p, text) for p in patterns)]

    signals = _only_present({"remote": remote, "ephemeral": ephemeral, "device": device})
    indicators = [
        {"key": "remote", "name": "Sinais de serviço remoto", "value": remote["count"]},
        {"key": "systems", "name": "Sistemas externos distintos", "value": len(systems)},
        {"key": "ephemeral", "name": "Sinais de troca pontual (consulta/transação)", "value": ephemeral["count"]},
        {"key": "device", "name": "Sinais de dispositivo físico", "value": device["count"]},
    ]

    if remote["terms"]:
        if ephemeral["count"] and len(systems) >= 3:
            size, rule = "XL", "serviço remoto com troca pontual e ≥ 3 sistemas distintos → XL"
        elif ephemeral["count"]:
            size, rule = "L", "serviço remoto com troca pontual → L"
        else:
            size, rule = "M", "serviço remoto sem troca pontual → M"
    elif device["terms"]:
        size, rule = "S", "dispositivo físico sem serviço remoto → S"
    else:
        return {
            "size": "XS",
            "rule": "nenhuma integração ou dispositivo → XS",
            "indicators": indicators,
            "signals": signals,
            "systems": systems,
            "no_evidence": True,
            "technical_justification": "Nenhuma integração, serviço remoto ou dispositivo citado; banco e UI não cruzam fronteiras.",
        }

    evidence = []
    if remote["terms"]:
        evidence.append(f"serviço(s) remoto(s) ({_terms(remote['terms'])})")
        if len(systems) > 1:
            evidence.append(f"{len(systems)} sistemas externos distintos")
        evidence.append(
            f"troca de informação efêmera/transacional ({_terms(ephemeral['terms'])})" if ephemeral["terms"]
            else "troca de informação perene (sem consulta/transação pontual)"
        )
    if device["terms"]:
        evidence.append(f"dispositivo físico ({_terms(device['terms'])})")
    return {
        "size": size,
        "rule": rule,
        "indicators": indicators,
        "signals": signals,
        "systems": systems,
        "no_evidence": False,
        "technical_justification": "Encontrado: " + "; ".join(evidence) + ".",
    }


def analyze_locally(story):
    """Análise completa por dimensão: tamanho, regra aplicada, indicadores e sinais com posições.

    As posições (`start`/`end`) se referem a `unicodedata.normalize("NFC", story)`, que também é
    devolvido em `story`.
    """
    story = unicodedata.normalize("NFC", story)
    text = _normalize(story)
    return {
        "story": story,
        "business_rules": _business_rules(text, story),
        "interface_elements": _interface(text),
        "boundaries": _boundaries(text),
    }


def classify_locally(story):
    """Retorna {categoria: {"tamanho", "justificativa"}} no mesmo formato da IA."""
    analysis = analyze_locally(story)
    return {
        category: {"tamanho": analysis[category]["size"], "justificativa": analysis[category]["technical_justification"]}
        for category in ("business_rules", "interface_elements", "boundaries")
    }

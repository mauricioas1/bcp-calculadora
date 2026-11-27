"""Coleta de responsabilidades a partir das evidências já produzidas pelos motores existentes.

Fontes: texto (local_classifier, sempre — D7), revisão visual do modo local e análise visual do modo inteligente.
Cada responsabilidade conta uma vez por história (presença); a força é a maior entre as fontes (sem dupla contagem).
"""

import re
import unicodedata

from .catalog import RESPONSIBILITIES, STRENGTH

SIGNAL_TO_RESPONSIBILITY = {
    "decision": "regra.decisao", "step": "regra.fluxo", "formula": "regra.validacao", "exception": "regra.excecao",
    "alternative_flow": "regra.alternativo", "new_context": "ui.tela_nova", "dynamic": "ui.dinamico",
    "remote": "int.remoto", "ephemeral": "int.pontual", "device": "int.dispositivo",
}
ELEMENT_TYPE_TO_RESPONSIBILITY = {
    "input": "ui.campo", "checkbox": "ui.campo", "button": "ui.acao", "link": "ui.acao", "table": "ui.lista",
    "list": "ui.lista", "card": "ui.lista", "message": "ui.mensagem", "modal": "ui.outro", "other": "ui.outro",
}
ASYNC_SYSTEMS = {"Mensageria", "Webhook"}

# Vocabulário para elementos devolvidos pela IA (só nomes livres): mapeamento determinístico.
NAME_VOCABULARY = [
    ("ui.campo", r"\b(campo|input|entrada|selec|select|combo|checkbox|caixa de selec|upload|data|calendario)"),
    ("ui.acao", r"\b(botao|botoes|link|acao|acoes|icone de acao)"),
    ("ui.lista", r"\b(tabela|lista|grade|grid|card|paginac)"),
    ("ui.mensagem", r"\b(mensage|erro|alerta|aviso|sucesso|notificac)"),
]
RULE_VOCABULARY = [("regra.validacao", r"\b(obrigat|valid|formato|calcul)")]
BOUNDARY_VOCABULARY = [
    ("int.dispositivo", r"\b(impressora|leitor|camera|biometri|dispositivo|scanner|qr)"),
    ("int.pontual", r"\b(consult|pagament|autoriza|transac|retorno)"),
    ("int.remoto", r"\b(api|integra|servico|sistema externo|serasa|sap|erp|crm|pix|banco)"),
]


def _norm(text):
    decomposed = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


class Collector:
    def __init__(self):
        self.found = {}

    def add(self, responsibility_id, kind, source, evidence=""):
        strength = STRENGTH[kind]
        entry = self.found.setdefault(responsibility_id, {"strength": 0.0, "sources": [], "evidence": []})
        entry["strength"] = max(entry["strength"], strength)
        if source not in entry["sources"]:
            entry["sources"].append(source)
        evidence = (evidence or "").strip()
        if evidence and evidence not in entry["evidence"] and len(entry["evidence"]) < 4:
            entry["evidence"].append(evidence[:160])

    def by_dimension(self):
        result = {}
        for responsibility_id, data in self.found.items():
            result.setdefault(RESPONSIBILITIES[responsibility_id][0], {})[responsibility_id] = data
        return result


def _text_evidence(collector, engine):
    from explanation import extract_snippet

    story = engine["story"]
    for dimension in ("business_rules", "interface_elements", "boundaries"):
        data = engine[dimension]
        for group, signal in data["signals"].items():
            responsibility_id = SIGNAL_TO_RESPONSIBILITY.get(group)
            if not responsibility_id:
                continue
            facts = [m for m in signal["matches"] if m["strength"] == "fato"]
            best = (facts or signal["matches"])[0]
            collector.add(responsibility_id, "fato" if facts else "indicio", "Texto",
                          extract_snippet(story, best["start"], best["end"]))
        if dimension == "interface_elements":
            terms = data["signals"].get("element", {}).get("terms", [])
            for kind in data["story_counts"]["by_type"]:
                collector.add(ELEMENT_TYPE_TO_RESPONSIBILITY[kind], "fato", "Texto",
                              "Citado no texto: " + ", ".join(terms[:4]) if terms else "")
        if dimension == "boundaries":
            for system in set(data.get("systems", [])) & ASYNC_SYSTEMS:
                collector.add("int.assincrono", "fato", "Texto", f"Sistema citado: {system}")


def _review_evidence(collector, review):
    from visual import merge

    for element in merge.confirmed_elements(review):
        source = "Telas " + ", ".join(str(i) for i in element["screens"]) if len(element["screens"]) > 1 else f"Tela {element['screens'][0]}"
        label = element["label"] or element["type"]
        collector.add(ELEMENT_TYPE_TO_RESPONSIBILITY[element["type"]], "fato", source, f"Confirmado: {label}")
        if element["dynamic"]:
            collector.add("ui.dinamico", "fato", source, f"Marcado como dinâmico: {label}")
    for screen in review["screens"]:
        if screen["kind"] == "contexto":
            continue
        if screen["kind"] == "nova":
            collector.add("ui.tela_nova", "fato", f"Tela {screen['index']}", "Tela marcada como nova")
        for element in screen["elements"]:
            if element["include"] and any("obrigat" in hint for hint in element["hints"]):
                collector.add("regra.validacao", "indicio", f"Tela {screen['index']}",
                              f"Possível campo obrigatório: {element['label']}")


def _classify(name, vocabulary):
    normalized = _norm(name)
    for responsibility_id, pattern in vocabulary:
        if re.search(pattern, normalized):
            return responsibility_id
    return None


def _ai_visual_evidence(collector, visual):
    """Elementos da análise visual da IA (modo inteligente): só os do escopo, mapeados por vocabulário."""
    for screen in visual.get("screens", []):
        if screen.get("status") != "analisada" or screen.get("kind") == "contexto":
            continue
        if screen.get("kind") == "nova":
            collector.add("ui.tela_nova", "indicio", f"Tela {screen['index']}", "IA: tela nova")
        for element in screen.get("elements", []):
            if not element.get("in_scope"):
                continue
            kind = "fato" if element.get("type") == "fato" else "indicio"
            vocabulary = {"interface_elements": NAME_VOCABULARY, "business_rules": RULE_VOCABULARY,
                          "boundaries": BOUNDARY_VOCABULARY}[element["dimension"]]
            responsibility_id = _classify(element["name"], vocabulary)
            if responsibility_id is None and element["dimension"] == "interface_elements":
                responsibility_id = "ui.outro"
            if responsibility_id:
                collector.add(responsibility_id, kind, f"Tela {screen['index']}", f"IA: {element['name']}")


def collect(engine, review=None, visual=None):
    """Retorna {dimensão: {responsabilidade: {strength, sources, evidence}}}."""
    collector = Collector()
    _text_evidence(collector, engine)
    if review is not None:
        _review_evidence(collector, review)
    if visual is not None:
        _ai_visual_evidence(collector, visual)
    return collector.by_dimension()

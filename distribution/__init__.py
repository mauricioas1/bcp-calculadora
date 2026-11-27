"""Distribuição da complexidade BCP por especialidade (Back-end × Front-end).

Extensão complementar: lê os pontos já calculados e os reparte, sem alterar a matriz BCP. Determinística (sem IA).
"""

from . import engine, evidence
from .catalog import CATALOG_VERSION, DIMENSIONS, RESPONSIBILITIES, SPECIALTIES

DIMENSION_LABELS = {
    "business_rules": "Regras de negócio",
    "interface_elements": "Elementos de interface",
    "boundaries": "Integrações e fronteiras",
}
BASIS_LABELS = {
    "evidencia": "Evidências da história",
    "inferencia": "Inferência: proporção das demais dimensões",
    "sem_evidencia": "Sem evidência — a definir",
    "ajuste": "Ajuste da Engenharia",
    "calculado": "Calculado automaticamente",
}
DISCLAIMER = "Distribuição da complexidade de negócio entre especialidades. Não representa horas de esforço."
LIMITATIONS = [
    "Os pesos do catálogo são uma calibração inicial fundamentada, não uma medição; revise-os com a Engenharia.",
    "As responsabilidades vêm de evidências no texto e nas telas: o que não estiver descrito não é considerado.",
    "Responsabilidades contam por presença (fato = 1,0; indício = 0,5), não pela quantidade de vezes em que aparecem.",
    "Plataformas do cliente (Web, Android, iOS) compartilham os mesmos BCP de Front-end; o esforço por plataforma é outro cálculo.",
]


def fmt(value, decimals=1):
    return f"{value:.{decimals}f}".replace(".", ",")


def tenths(value):
    return fmt(value / 10)


def build(engine_output, points, review=None, visual=None):
    """engine_output: local_classifier.analyze_locally (sempre local — D7); points: {dimensão: BCP}."""
    responsibilities = evidence.collect(engine_output, review=review, visual=visual)
    calculated = engine.distribute(points, responsibilities)
    sizes = {d: engine_output[d]["size"] for d in DIMENSIONS}
    return present(calculated, sizes)


def present(calculated, sizes):
    """Converte o resultado do motor (décimos) em dados para a interface, com textos e memória de cálculo."""
    dimensions = []
    for item in calculated["dimensions"]:
        share = item.get("share_backend")
        dimensions.append({
            **item,
            "responsibilities": item.get("responsibilities", []),
            "label": DIMENSION_LABELS[item["dimension"]],
            "size": sizes.get(item["dimension"], ""),
            "backend": item["backend_tenths"] / 10,
            "frontend": item["frontend_tenths"] / 10,
            "undetermined": item["undetermined_tenths"] / 10,
            "share_backend": round(share, 4) if share is not None else None,
            "basis_label": BASIS_LABELS[item["basis"]],
            "formula": _formula(item, calculated.get("rules", {})),
        })
    specialties = [{**s, "points": s["tenths"] / 10} for s in calculated["specialties"]]
    undetermined = {**calculated["undetermined"], "points": calculated["undetermined"]["tenths"] / 10}
    result = {
        "catalog_version": calculated["catalog_version"],
        "total": calculated["total_tenths"] / 10,
        "complete": calculated["complete"],
        "specialties": specialties,
        "undetermined": undetermined,
        "dimensions": dimensions,
        "rules": calculated.get("rules", {}),
        "disclaimer": DISCLAIMER,
    }
    result["justification"] = _justification(result)
    result["highlights"] = _highlights(dimensions)
    result["human_review"] = _human_review(result)
    result["memory"] = {
        "criteria": [
            {"id": rid, "dimension": DIMENSION_LABELS[dim], "label": label, "backend": w, "frontend": round(1 - w, 2),
             "rationale": rationale}
            for rid, (dim, label, w, rationale) in RESPONSIBILITIES.items()
        ],
        "formulas": [
            "Força de cada responsabilidade: fato = 1,0; indício = 0,5 (presença, não contagem).",
            "Participação Back-end da dimensão = Σ(força × peso Back-end) ÷ Σ força.",
            "Back-end da dimensão = arredondar(BCP da dimensão × participação; passo de 0,1, meio para cima). "
            "Front-end = BCP da dimensão − Back-end.",
            "Total Back-end + Total Front-end + A definir = BCP total (exato).",
            "Percentuais pelo método do maior resto, somando 100%.",
            "Camada ausente: sem nenhuma evidência de tela, tudo vai para Back-end; sem nenhuma evidência de servidor, "
            "tudo vai para Front-end (com aviso).",
            "Dimensão sem evidência: usa a participação Back-end média das dimensões com evidência, ponderada pelos BCP.",
        ],
        "limitations": LIMITATIONS,
    }
    return result


def _formula(item, rules):
    p = item["points"]
    if item["basis"] == "sem_evidencia":
        return f"Sem evidência: {fmt(p, 0)} BCP ficam a definir."
    if item["basis"] == "ajuste":
        return (f"Ajuste: {round(item['share_backend'] * 100)}% Back-end → Back-end = arred({fmt(p, 0)} × "
                f"{fmt(item['share_backend'], 2)}) = {tenths(item['backend_tenths'])}; Front-end = {tenths(item['frontend_tenths'])}.")
    if item["basis"] == "calculado":
        return f"Mantido o cálculo automático: Back-end {tenths(item['backend_tenths'])}, Front-end {tenths(item['frontend_tenths'])}."
    share = item["share_backend"]
    if item["basis"] == "inferencia":
        prefix = f"Sem evidência própria; participação Back-end média das demais dimensões = {fmt(share, 4)}"
    else:
        parts = [f"{fmt(r['strength'])}×{fmt(r['applied_backend_weight'], 2)}" for r in item["responsibilities"]]
        weight = sum(r["strength"] for r in item["responsibilities"])
        prefix = f"Participação Back-end = ({' + '.join(parts)}) ÷ {fmt(weight)} = {fmt(share, 4)}"
        if rules.get("client_absent") or rules.get("server_absent"):
            prefix += " (pesos ajustados pela regra da camada ausente)"
    return (f"{prefix} → Back-end = arred({fmt(p, 0)} × {fmt(share, 4)}) = {tenths(item['backend_tenths'])}; "
            f"Front-end = {fmt(p, 0)} − {tenths(item['backend_tenths'])} = {tenths(item['frontend_tenths'])}.")


def _justification(result):
    backend, frontend = result["specialties"]
    undetermined = result["undetermined"]
    rules = result["rules"]
    if backend["tenths"] == 0 and frontend["tenths"] == 0:
        return "Não há evidências suficientes para distribuir a complexidade entre as especialidades. Defina a distribuição na validação."
    if rules.get("client_absent"):
        text = "Toda a complexidade com evidência foi atribuída ao Back-end: a história não descreve telas nem interação do usuário."
    elif rules.get("server_absent"):
        text = "Toda a complexidade com evidência foi atribuída ao Front-end: a história não descreve regras no servidor, integrações nem persistência."
    elif backend["tenths"] == frontend["tenths"]:
        text = "A complexidade está dividida igualmente entre Back-end e Front-end."
    else:
        main = backend if backend["tenths"] > frontend["tenths"] else frontend
        key = "backend_tenths" if main is backend else "frontend_tenths"
        top = max(result["dimensions"], key=lambda d: d[key])
        text = f"A maior parte da complexidade está no {main['label']} ({main['percent']}%), puxada por {top['label']}."
    if undetermined["tenths"]:
        text += f" {tenths(undetermined['tenths'])} BCP ainda precisam ser definidos pela Engenharia."
    return text


def _highlights(dimensions):
    """Principais responsabilidades por especialidade, ordenadas pela contribuição em BCP."""
    totals = {"backend": {}, "frontend": {}}
    for item in dimensions:
        responsibilities = item["responsibilities"]
        weight = sum(r["strength"] for r in responsibilities)
        if item["basis"] != "evidencia" or not weight:
            continue
        for r in responsibilities:
            share = r["strength"] / weight
            for specialty, w in (("backend", r["applied_backend_weight"]), ("frontend", 1 - r["applied_backend_weight"])):
                contribution = item["points"] * share * w
                if contribution > 0 and w >= 0.5:  # só onde a especialidade tem papel predominante ou compartilhado
                    totals[specialty][r["label"]] = totals[specialty].get(r["label"], 0) + contribution
    return {specialty: [label for label, _ in sorted(items.items(), key=lambda pair: -pair[1])[:5]]
            for specialty, items in totals.items()}


def _human_review(result):
    rules = result["rules"]
    items = []
    if rules.get("client_absent"):
        items.append("Nenhuma evidência de tela ou interação do usuário: toda a complexidade foi atribuída ao Back-end. Confirme se não há trabalho de interface.")
    if rules.get("server_absent"):
        items.append("Nenhuma evidência de regra no servidor, integração ou persistência: toda a complexidade foi atribuída ao Front-end. Confirme se ações como \"salvar\" gravam dados.")
    for dimension in rules.get("inferred_dimensions", []):
        items.append(f"A dimensão {DIMENSION_LABELS[dimension]} não tem evidência própria: foi distribuída na proporção das demais dimensões.")
    missing = [d["label"] for d in result["dimensions"] if d["basis"] == "sem_evidencia"]
    if missing:
        items.append(f"Sem evidências para distribuir: {', '.join(missing)}. Defina a distribuição na validação.")
    return items


__all__ = ["build", "present", "engine", "evidence", "CATALOG_VERSION", "SPECIALTIES"]

"""Motor determinístico de distribuição Back-end × Front-end (SPEC RF3).

Aritmética em décimos de BCP inteiros: B_d + F_d + U_d = P_d por dimensão e B + F + U = T no total, sempre exato.
Nunca altera os pontos BCP: só os reparte.
"""

from .catalog import (
    CATALOG_VERSION, CLIENT_EVIDENCE, DIMENSIONS, SERVER_EVIDENCE, SPECIALTIES, VALID_POINTS, backend_weight, label_of,
    rationale_of,
)

EPSILON = 1e-9


def round_tenths(points_tenths, share):
    """arred(P·share) em décimos, meio para cima."""
    return int(points_tenths * share + 0.5 + EPSILON)


def percentages(values):
    """Inteiros que somam 100 (maior resto; empate pela ordem). Lista vazia/zero → zeros."""
    total = sum(values)
    if total <= 0:
        return [0 for _ in values]
    exact = [value * 100 / total for value in values]
    result = [int(x + EPSILON) for x in exact]
    order = sorted(range(len(values)), key=lambda i: (-(exact[i] - result[i]), i))
    for i in order[:100 - sum(result)]:
        result[i] += 1
    return result


def distribute(points, responsibilities):
    """points: {dimensão: BCP}; responsibilities: saída de evidence.collect."""
    found_ids = {rid for items in responsibilities.values() for rid in items}
    has_client = bool(found_ids & CLIENT_EVIDENCE)
    has_server = bool(found_ids & SERVER_EVIDENCE)
    client_absent = has_server and not has_client
    server_absent = has_client and not has_server

    def applied_weight(rid):
        if client_absent:
            return 1.0
        if server_absent:
            return 0.0
        return backend_weight(rid)

    shares, details = {}, {}
    for dimension in DIMENSIONS:
        items = responsibilities.get(dimension, {})
        total_strength = sum(item["strength"] for item in items.values())
        details[dimension] = [{
            "id": rid,
            "label": label_of(rid),
            "strength": item["strength"],
            "catalog_backend_weight": backend_weight(rid),
            "applied_backend_weight": applied_weight(rid),
            "rationale": rationale_of(rid),
            "sources": item["sources"],
            "evidence": item["evidence"],
        } for rid, item in sorted(items.items(), key=lambda pair: pair[0])]
        shares[dimension] = (
            sum(item["strength"] * applied_weight(rid) for rid, item in items.items()) / total_strength
            if total_strength else None
        )

    evidenced = [d for d in DIMENSIONS if shares[d] is not None]
    evidenced_points = sum(points[d] for d in evidenced)
    overall = sum(points[d] * shares[d] for d in evidenced) / evidenced_points if evidenced else None

    dimensions, inferred = [], []
    for dimension in DIMENSIONS:
        p10 = points[dimension] * 10
        share, basis = shares[dimension], "evidencia"
        if share is None and overall is not None:
            share, basis = overall, "inferencia"  # D4
            inferred.append(dimension)
        if share is None:
            backend, frontend, undetermined, basis = 0, 0, p10, "sem_evidencia"
        else:
            backend = round_tenths(p10, share)
            frontend, undetermined = p10 - backend, 0
        dimensions.append({
            "dimension": dimension,
            "points": points[dimension],
            "backend_tenths": backend,
            "frontend_tenths": frontend,
            "undetermined_tenths": undetermined,
            "share_backend": share,
            "basis": basis,
            "responsibilities": details[dimension],
        })

    result = _totals(dimensions)
    result["rules"] = {
        "client_absent": client_absent,
        "server_absent": server_absent,
        "inferred_dimensions": inferred,
        "overall_share_backend": overall,
    }
    return result


def _totals(dimensions):
    b = sum(d["backend_tenths"] for d in dimensions)
    f = sum(d["frontend_tenths"] for d in dimensions)
    u = sum(d["undetermined_tenths"] for d in dimensions)
    total = b + f + u
    pb, pf, pu = percentages([b, f, u])
    return {
        "catalog_version": CATALOG_VERSION,
        "total_tenths": total,
        "specialties": [
            {**SPECIALTIES[0], "tenths": b, "percent": pb},
            {**SPECIALTIES[1], "tenths": f, "percent": pf},
        ],
        "undetermined": {"tenths": u, "percent": pu},
        "complete": u == 0,
        "dimensions": dimensions,
    }


class AdjustmentError(ValueError):
    pass


def apply_adjustments(calculated_dimensions, adjustments):
    """Aplica percentuais Back-end validados pela Engenharia a uma distribuição calculada.

    calculated_dimensions: [{dimension, points, backend_tenths, frontend_tenths, undetermined_tenths}]
    adjustments: {dimensão: percentual Back-end inteiro, múltiplo de 5, 0–100}
    """
    if not isinstance(calculated_dimensions, list) or len(calculated_dimensions) != len(DIMENSIONS):
        raise AdjustmentError("Distribuição calculada inválida.")
    by_dimension = {}
    for item in calculated_dimensions:
        if not isinstance(item, dict) or item.get("dimension") not in DIMENSIONS or item["dimension"] in by_dimension:
            raise AdjustmentError("Distribuição calculada inválida.")
        values = [item.get(key) for key in ("points", "backend_tenths", "frontend_tenths", "undetermined_tenths")]
        if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in values):
            raise AdjustmentError("Distribuição calculada inválida.")
        points, b, f, u = values
        if points not in VALID_POINTS or b + f + u != points * 10:
            raise AdjustmentError("Os pontos não conferem com a matriz BCP.")
        by_dimension[item["dimension"]] = {"dimension": item["dimension"], "points": points,
                                           "backend_tenths": b, "frontend_tenths": f, "undetermined_tenths": u}
    if not isinstance(adjustments, dict) or not adjustments:
        raise AdjustmentError("Informe ao menos um ajuste.")
    changes, dimensions = [], []
    for dimension in DIMENSIONS:
        current = by_dimension[dimension]
        if dimension in adjustments:
            percent = adjustments[dimension]
            if isinstance(percent, bool) or not isinstance(percent, int) or not 0 <= percent <= 100 or percent % 5:
                raise AdjustmentError("Os percentuais devem ser inteiros de 0 a 100, em passos de 5.")
            p10 = current["points"] * 10
            backend = round_tenths(p10, percent / 100)
            after = {**current, "backend_tenths": backend, "frontend_tenths": p10 - backend, "undetermined_tenths": 0,
                     "share_backend": percent / 100, "basis": "ajuste"}
            changes.append({"dimension": dimension, "percent_backend": percent,
                            "before": {k: current[k] for k in ("backend_tenths", "frontend_tenths", "undetermined_tenths")},
                            "after": {k: after[k] for k in ("backend_tenths", "frontend_tenths", "undetermined_tenths")}})
            dimensions.append(after)
        else:
            dimensions.append({**current, "basis": "calculado"})
    unknown = set(adjustments) - set(DIMENSIONS)
    if unknown:
        raise AdjustmentError("Dimensão desconhecida no ajuste.")
    return _totals(dimensions), changes

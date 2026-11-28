"""Distribuição da complexidade por especialidade: invariantes, fórmula, cenários, ajustes e API."""
import itertools
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as app_module  # noqa: E402
import distribution  # noqa: E402
from distribution import engine  # noqa: E402
from distribution.catalog import DIMENSIONS, RESPONSIBILITIES, VALID_POINTS  # noqa: E402
from fixtures import STORIES  # noqa: E402
from local_classifier import analyze_locally  # noqa: E402
from test_local_classifier import BASELINE  # noqa: E402

POINTS = {"XS": 1, "S": 2, "M": 3, "L": 5, "XL": 8}
BACKEND_ONLY = ("Diariamente, sincronizar o catálogo de produtos com o ERP por meio de uma API e, se houver divergência "
                "de preço, registrar na fila de reprocessamento.")
FRONTEND_ONLY = "Na tela de perfil já existente, incluir os campos apelido e telefone e um botão salvar."


def resp(*items):
    """[(id, força)] → formato de evidence.collect."""
    result = {}
    for rid, strength in items:
        result.setdefault(RESPONSIBILITIES[rid][0], {})[rid] = {"strength": strength, "sources": ["Texto"], "evidence": []}
    return result


def from_story(story):
    engine_output = analyze_locally(story)
    points = {d: POINTS[engine_output[d]["size"]] for d in DIMENSIONS}
    return distribution.build(engine_output, points), points


def split(result):
    backend, frontend = result["specialties"]
    return backend["points"], frontend["points"], result["undetermined"]["points"]


class InvariantTest(unittest.TestCase):
    RESPONSIBILITY_SETS = [
        resp(),
        resp(("regra.decisao", 1.0)),
        resp(("ui.campo", 1.0), ("ui.acao", 0.5)),
        resp(("regra.validacao", 0.5), ("ui.lista", 1.0), ("int.remoto", 1.0)),
        resp(("regra.fluxo", 1.0), ("regra.excecao", 0.5), ("ui.tela_nova", 1.0), ("int.pontual", 0.5), ("int.dispositivo", 1.0)),
        resp(*[(rid, 1.0) for rid in RESPONSIBILITIES]),
    ]

    def all_cases(self):
        for combo in itertools.product(VALID_POINTS, repeat=3):
            for responsibilities in self.RESPONSIBILITY_SETS:
                yield dict(zip(DIMENSIONS, combo)), responsibilities

    def test_i1_i2_i3_conservation_percent_and_bounds(self):
        for points, responsibilities in self.all_cases():
            result = engine.distribute(points, responsibilities)
            b, f = (s["tenths"] for s in result["specialties"])
            u = result["undetermined"]["tenths"]
            self.assertEqual(b + f + u, sum(points.values()) * 10)
            self.assertEqual(result["total_tenths"], sum(points.values()) * 10)
            self.assertEqual(sum(s["percent"] for s in result["specialties"]) + result["undetermined"]["percent"], 100)
            for item in result["dimensions"]:
                p10 = item["points"] * 10
                self.assertEqual(item["backend_tenths"] + item["frontend_tenths"] + item["undetermined_tenths"], p10)
                for key in ("backend_tenths", "frontend_tenths", "undetermined_tenths"):
                    self.assertTrue(0 <= item[key] <= p10)

    def test_i4_deterministic(self):
        for name, story in STORIES.items():
            with self.subTest(story=name):
                self.assertEqual(from_story(story)[0], from_story(story)[0])

    def test_i5_bcp_untouched(self):
        for name, expected in BASELINE.items():
            body = app_module.app.test_client().post("/api/classificar", json={"story": STORIES[name], "mode": "local"}).get_json()
            with self.subTest(story=name):
                self.assertEqual(body["total"], expected[3])
                self.assertEqual(body["analysis"]["distribution"]["total"], expected[3])


class FormulaTest(unittest.TestCase):
    def dim(self, result, dimension):
        return next(d for d in result["dimensions"] if d["dimension"] == dimension)

    def test_f1_rules(self):
        result = engine.distribute({"business_rules": 3, "interface_elements": 1, "boundaries": 5},
                                   resp(("regra.decisao", 1.0), ("regra.validacao", 1.0), ("regra.excecao", 1.0), ("ui.mensagem", 1.0),
                                        ("int.remoto", 1.0), ("int.pontual", 0.5)))
        rules = self.dim(result, "business_rules")
        self.assertAlmostEqual(rules["share_backend"], (0.75 + 0.50 + 0.60) / 3)
        self.assertEqual((rules["backend_tenths"], rules["frontend_tenths"]), (19, 11))

    def test_f2_boundaries_with_hint(self):
        result = engine.distribute({"business_rules": 1, "interface_elements": 1, "boundaries": 5},
                                   resp(("ui.campo", 1.0), ("int.remoto", 1.0), ("int.pontual", 0.5)))
        boundaries = self.dim(result, "boundaries")
        self.assertAlmostEqual(boundaries["share_backend"], (0.90 + 0.5 * 0.80) / 1.5)
        self.assertEqual((boundaries["backend_tenths"], boundaries["frontend_tenths"]), (43, 7))

    def test_f3_half_up(self):
        self.assertEqual(engine.round_tenths(10, 0.25), 3)    # 2,5 décimos → 3
        self.assertEqual(engine.round_tenths(30, 0.6166666666666667), 19)  # 18,5 → 19 (sem erro de ponto flutuante)
        self.assertEqual(engine.round_tenths(10, 0.24), 2)

    def test_f4_percent_largest_remainder(self):
        self.assertEqual(engine.percentages([10, 10, 10]), [34, 33, 33])
        self.assertEqual(engine.percentages([63, 27, 0]), [70, 30, 0])
        self.assertEqual(engine.percentages([0, 0, 0]), [0, 0, 0])

    def test_f5_strength_matters(self):
        strong = engine.distribute({"business_rules": 1, "interface_elements": 1, "boundaries": 8},
                                   resp(("ui.campo", 1.0), ("regra.decisao", 1.0), ("int.remoto", 1.0), ("int.dispositivo", 1.0)))
        weak = engine.distribute({"business_rules": 1, "interface_elements": 1, "boundaries": 8},
                                 resp(("ui.campo", 1.0), ("regra.decisao", 1.0), ("int.remoto", 1.0), ("int.dispositivo", 0.5)))
        self.assertGreater(self.dim(weak, "boundaries")["backend_tenths"], self.dim(strong, "boundaries")["backend_tenths"])

    def test_f6_text_and_image_count_once(self):
        story = "Como analista, quero uma tela com uma tabela de propostas e um botão de exportar."
        engine_output = analyze_locally(story)
        review = {"screens": [{"index": 1, "kind": "alteracao", "status": "analisada", "hints": [], "limitations": [],
                               "elements": [{"type": "table", "label": "Propostas", "include": True, "dynamic": False, "hints": []}]}]}
        collected = distribution.evidence.collect(engine_output, review=review)
        table = collected["interface_elements"]["ui.lista"]
        self.assertEqual(table["strength"], 1.0)
        self.assertEqual(table["sources"], ["Texto", "Tela 1"])
        self.assertEqual(list(collected["interface_elements"]).count("ui.lista"), 1)


class ScenarioTest(unittest.TestCase):
    def test_c1_checkout_pix(self):
        result, _ = from_story(STORIES["checkout_pix"])
        self.assertEqual(split(result), (6.3, 2.7, 0.0))
        self.assertEqual([s["percent"] for s in result["specialties"]], [70, 30])
        self.assertTrue(result["complete"])

    def test_c2_credit_approval(self):
        result, _ = from_story(STORIES["credito_completo"])
        self.assertEqual(split(result), (10.7, 7.3, 0.0))
        self.assertEqual([s["percent"] for s in result["specialties"]], [59, 41])

    def test_c3_backend_only(self):
        result, _ = from_story(BACKEND_ONLY)
        self.assertEqual(split(result), (7.0, 0.0, 0.0))
        self.assertTrue(result["rules"]["client_absent"])
        self.assertTrue(any("Nenhuma evidência de tela" in item for item in result["human_review"]))

    def test_c4_frontend_only(self):
        result, _ = from_story(FRONTEND_ONLY)
        self.assertEqual(split(result), (0.0, 3.0, 0.0))
        self.assertTrue(result["rules"]["server_absent"])
        self.assertTrue(any("salvar" in item for item in result["human_review"]))

    def test_c5_no_evidence(self):
        result, _ = from_story(STORIES["sem_evidencia"])
        self.assertEqual(split(result), (0.0, 0.0, 3.0))
        self.assertEqual(result["undetermined"]["percent"], 100)
        self.assertFalse(result["complete"])
        self.assertTrue(result["human_review"])
        self.assertIn("Não há evidências suficientes", result["justification"])

    def test_c6_inferred_dimension(self):
        result, _ = from_story(BACKEND_ONLY)
        interface = next(d for d in result["dimensions"] if d["dimension"] == "interface_elements")
        self.assertEqual(interface["basis"], "inferencia")
        self.assertIn("interface_elements", result["rules"]["inferred_dimensions"])

    def test_c7_c8_review_screens(self):
        story = "Ao enviar a proposta, consultar o Serasa e, se houver restrição, bloquear."
        review = {"screens": [
            {"index": 1, "kind": "nova", "status": "analisada", "hints": [], "limitations": [],
             "elements": [{"type": "table", "label": "Histórico", "include": True, "dynamic": False, "hints": []}]},
            {"index": 2, "kind": "contexto", "status": "analisada", "hints": [], "limitations": [],
             "elements": [{"type": "checkbox", "label": "Aceite", "include": True, "dynamic": False, "hints": []}]},
        ]}
        body = app_module.app.test_client().post("/api/classificar", json={"story": story, "mode": "local", "visual_review": review}).get_json()
        interface = next(d for d in body["analysis"]["distribution"]["dimensions"] if d["dimension"] == "interface_elements")
        ids = {r["id"]: r for r in interface["responsibilities"]}
        self.assertEqual(ids["ui.lista"]["sources"], ["Tela 1"])
        self.assertIn("ui.tela_nova", ids)
        self.assertNotIn("ui.campo", ids)  # a caixa de seleção estava numa tela de contexto

    def test_c9_intelligent_mode_uses_local_extractor(self):
        os.environ["GEMINI_API_KEY"] = "chave-de-teste"
        original = app_module._call_gemini
        app_module._call_gemini = lambda *args: {
            "business_rules": {"tamanho": "L", "justificativa": "x"},
            "interface_elements": {"tamanho": "S", "justificativa": "y"},
            "boundaries": {"tamanho": "M", "justificativa": "z"},
        }
        try:
            body = app_module.app.test_client().post("/api/classificar", json={"story": STORIES["checkout_pix"], "mode": "inteligente"}).get_json()
        finally:
            app_module._call_gemini = original
            os.environ.pop("GEMINI_API_KEY", None)
        dist = body["analysis"]["distribution"]
        self.assertEqual(body["source"], "ia")
        self.assertEqual(dist["total"], 5 + 2 + 3)  # pontos da IA
        responsibility_ids = {r["id"] for d in dist["dimensions"] for r in d["responsibilities"]}
        self.assertIn("regra.decisao", responsibility_ids)  # evidência do extrator local

    def test_ai_visual_elements_mapped_by_vocabulary(self):
        visual = {"screens": [{"index": 1, "status": "analisada", "kind": "nova", "elements": [
            {"name": "Campo CPF", "dimension": "interface_elements", "type": "fato", "in_scope": True},
            {"name": "Tabela de propostas", "dimension": "interface_elements", "type": "inferencia", "in_scope": True},
            {"name": "Botão fora", "dimension": "interface_elements", "type": "fato", "in_scope": False},
        ]}]}
        collected = distribution.evidence.collect(analyze_locally("Texto qualquer sem evidências de interface aqui."), visual=visual)
        interface = collected["interface_elements"]
        self.assertEqual(interface["ui.campo"]["strength"], 1.0)
        self.assertEqual(interface["ui.lista"]["strength"], 0.5)
        self.assertNotIn("ui.acao", interface)


class AdjustmentTest(unittest.TestCase):
    def calculated(self):
        result, _ = from_story(STORIES["checkout_pix"])
        return result, [{k: d[k] for k in ("dimension", "points", "backend_tenths", "frontend_tenths", "undetermined_tenths")}
                        for d in result["dimensions"]]

    def post(self, **payload):
        return app_module.app.test_client().post("/api/distribuicao/validar", json=payload)

    def test_v1_adjust_preserves_total(self):
        result, dims = self.calculated()
        response = self.post(dimensions=dims, adjustments={"business_rules": 40},
                             justification="Regra de cupom fica na tela, validada pelo time.", responsible="Time Checkout")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        validated = body["validated"]
        rules = next(d for d in validated["dimensions"] if d["dimension"] == "business_rules")
        self.assertEqual((rules["backend"], rules["frontend"]), (1.2, 1.8))
        self.assertEqual(validated["total"], result["total"])
        backend, frontend = validated["specialties"]
        self.assertEqual(round(backend["points"] + frontend["points"], 1), 9.0)
        self.assertEqual(rules["basis"], "ajuste")

    def test_v2_adjust_undetermined(self):
        result, _ = from_story(STORIES["sem_evidencia"])
        dims = [{k: d[k] for k in ("dimension", "points", "backend_tenths", "frontend_tenths", "undetermined_tenths")}
                for d in result["dimensions"]]
        validated = self.post(dimensions=dims, adjustments={d: 50 for d in DIMENSIONS},
                              justification="Alteração de texto estático, metade de cada lado.").get_json()["validated"]
        self.assertEqual(validated["undetermined"]["points"], 0)
        self.assertTrue(validated["complete"])

    def test_v3_invalid_percent(self):
        _, dims = self.calculated()
        for value in (-5, 105, 42, 50.0, "50", True):
            with self.subTest(value=value):
                response = self.post(dimensions=dims, adjustments={"business_rules": value}, justification="Justificativa suficiente aqui.")
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.post(dimensions=dims, adjustments={"foguete": 50}, justification="Justificativa suficiente aqui.").status_code, 400)
        self.assertEqual(self.post(dimensions=dims, adjustments={}, justification="Justificativa suficiente aqui.").status_code, 400)

    def test_v4_justification_required(self):
        _, dims = self.calculated()
        for justification in (None, "", "curta demais"):
            self.assertEqual(self.post(dimensions=dims, adjustments={"business_rules": 50}, justification=justification).status_code, 400)

    def test_v5_points_must_match_matrix(self):
        _, dims = self.calculated()
        dims[0] = {**dims[0], "points": 4, "backend_tenths": 20, "frontend_tenths": 20}
        self.assertEqual(self.post(dimensions=dims, adjustments={"business_rules": 50}, justification="Justificativa suficiente aqui.").status_code, 400)
        _, dims = self.calculated()
        dims[0] = {**dims[0], "backend_tenths": dims[0]["backend_tenths"] + 1}
        self.assertEqual(self.post(dimensions=dims, adjustments={"business_rules": 50}, justification="Justificativa suficiente aqui.").status_code, 400)

    def test_v6_record(self):
        _, dims = self.calculated()
        record = self.post(dimensions=dims, adjustments={"boundaries": 100}, justification="Integração 100% no servidor, sem tela.",
                           responsible="  Ana  ").get_json()["record"]
        self.assertEqual(record["responsible"], "Ana")
        self.assertTrue(record["timestamp"].endswith("+00:00"))
        self.assertEqual(record["catalog_version"], distribution.CATALOG_VERSION)
        change = record["changes"][0]
        self.assertEqual(change["dimension"], "boundaries")
        self.assertEqual(change["before"], {"backend_tenths": 43, "frontend_tenths": 7, "undetermined_tenths": 0})
        self.assertEqual(change["after"], {"backend_tenths": 50, "frontend_tenths": 0, "undetermined_tenths": 0})

    def test_v7_html_returned_as_text(self):
        _, dims = self.calculated()
        record = self.post(dimensions=dims, adjustments={"boundaries": 50},
                           justification="<script>alert(1)</script> ajuste de teste").get_json()["record"]
        self.assertIn("<script>", record["justification"])  # escapado só na exibição


class ApiShapeTest(unittest.TestCase):
    def test_a1_a2_shape(self):
        body = app_module.app.test_client().post("/api/classificar", json={"story": STORIES["checkout_pix"]}).get_json()
        dist = body["analysis"]["distribution"]
        for key in ("catalog_version", "total", "complete", "specialties", "undetermined", "dimensions", "justification",
                    "highlights", "human_review", "memory", "disclaimer"):
            self.assertIn(key, dist)
        self.assertEqual([s["id"] for s in dist["specialties"]], ["backend", "frontend"])
        self.assertEqual(dist["specialties"][1]["platforms"], ["web"])
        for field in ("sizes", "values", "total", "justifications", "criteria", "source"):
            self.assertIn(field, body)
        self.assertEqual(len(dist["memory"]["criteria"]), len(RESPONSIBILITIES))
        self.assertTrue(all("arred(" in d["formula"] for d in dist["dimensions"]))

    def test_a3_page(self):
        html = app_module.app.test_client().get("/").get_data(as_text=True)
        self.assertIn("Distribuição da complexidade por especialidade", html)
        self.assertIn("Memória de cálculo", html)
        # A validação manual e a exportação JSON saíram da tela (a API /api/distribuicao/validar continua).
        self.assertNotIn("Validar distribuição", html)
        self.assertNotIn("Exportar memória de cálculo", html)
        self.assertIn("distribution.js", html)


if __name__ == "__main__":
    unittest.main()

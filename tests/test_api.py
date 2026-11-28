import os
import sys
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as app_module  # noqa: E402
from fixtures import STORIES  # noqa: E402

CATEGORIES = app_module.CATEGORIES


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()
        self._original_key = os.environ.pop("GEMINI_API_KEY", None)
        self._original_call = app_module._call_gemini

    def tearDown(self):
        app_module._call_gemini = self._original_call
        os.environ.pop("GEMINI_API_KEY", None)
        if self._original_key is not None:
            os.environ["GEMINI_API_KEY"] = self._original_key

    def classify(self, story, mode=None):
        return self.client.post("/api/classificar", json={"story": story, **({"mode": mode} if mode else {})})


class LocalEngineTest(ApiTestCase):
    def test_a1_without_key_uses_local_and_returns_analysis(self):
        response = self.classify(STORIES["credito_completo"])
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        self.assertEqual(body["source"], "local")
        analysis = body["analysis"]
        self.assertEqual(set(analysis), {"mode", "images", "summary", "dimensions", "visual", "human_review", "distribution", "split_suggestion", "objective"})
        self.assertEqual(analysis["mode"], "textual")
        self.assertEqual(analysis["images"], {"attached": 0, "analyzed": 0, "ignored": 0})
        self.assertIsNone(analysis["visual"])
        self.assertEqual(analysis["human_review"], [])
        self.assertEqual(set(analysis["dimensions"]), set(CATEGORIES))
        for dimension in analysis["dimensions"].values():
            for field in ("label", "size", "points", "level", "justification", "factors", "criterion", "no_evidence", "technical"):
                self.assertIn(field, dimension)

    def test_a2_legacy_fields_preserved(self):
        body = self.classify(STORIES["checkout_pix"]).get_json()
        for field in ("sizes", "values", "total", "justifications", "criteria", "source"):
            self.assertIn(field, body)

    def test_a3_analysis_consistent_with_score(self):
        for name, story in STORIES.items():
            body = self.classify(story).get_json()
            with self.subTest(story=name):
                self.assertEqual(body["analysis"]["summary"]["total"], body["total"])
                self.assertEqual(body["total"], sum(body["values"].values()))
                for category in CATEGORIES:
                    dimension = body["analysis"]["dimensions"][category]
                    self.assertEqual(dimension["points"], body["values"][category])
                    self.assertEqual(dimension["size"], body["sizes"][category])
                    self.assertTrue(dimension["criterion"])
                    self.assertFalse(dimension["criterion"].lower().startswith("use "))


class AiEngineTest(ApiTestCase):
    def test_a4_ai_factors_sanitized(self):
        os.environ["GEMINI_API_KEY"] = "chave-de-teste"
        story = "Ao confirmar o pedido, integrar com o SAP para baixar o estoque e exibir o saldo."
        app_module._call_gemini = lambda *args: {
            "business_rules": {"tamanho": "s", "justificativa": "Processo curto.", "fatores": []},
            "interface_elements": {"tamanho": "XS", "justificativa": "Só exibe o saldo."},
            "boundaries": {
                "tamanho": "M",
                "justificativa": "Integra com o SAP.",
                "fatores": [
                    {"descricao": "Integração com o SAP", "tipo": "fato", "trecho": "integrar com o SAP"},
                    {"descricao": "Inventado", "tipo": "fato", "trecho": "chamar o Serasa"},
                ],
            },
        }
        body = self.classify(story, mode="inteligente").get_json()
        self.assertEqual(body["source"], "ia")
        self.assertEqual(body["sizes"]["business_rules"], "S")
        factors = body["analysis"]["dimensions"]["boundaries"]["factors"]
        self.assertEqual(
            factors[0], {"descricao": "Integração com o SAP", "tipo": "fato", "trecho": "integrar com o SAP", "fonte": ""}
        )
        self.assertEqual(factors[1]["trecho"], "")
        self.assertEqual(body["analysis"]["dimensions"]["interface_elements"]["factors"], [])
        self.assertEqual(body["analysis"]["dimensions"]["boundaries"]["technical"]["engine"], "ia")

    def test_a5_ai_failure_falls_back_to_local(self):
        os.environ["GEMINI_API_KEY"] = "chave-de-teste"

        def failing(*args):
            raise urllib.error.URLError("sem rede")

        app_module._call_gemini = failing
        body = self.classify(STORIES["checkout_pix"], mode="inteligente").get_json()
        self.assertEqual(body["source"], "local")
        self.assertIn("analysis", body)


class ValidationTest(ApiTestCase):
    def test_a6_story_limits(self):
        self.assertEqual(self.classify("curta demais").status_code, 400)
        story = ("palavra " * 9000)[:70000]
        self.assertEqual(len(story), 70000)
        self.assertEqual(self.classify(story).status_code, 200)
        self.assertEqual(self.classify(story + "x").status_code, 400)

    def test_a7_calculate_unchanged(self):
        response = self.client.post(
            "/api/calculate",
            json={"selections": {"business_rules": "M", "interface_elements": "XL", "boundaries": "XS"}},
        )
        self.assertEqual(response.get_json()["total"], 12)
        self.assertEqual(self.client.post("/api/calculate", json={"selections": {}}).status_code, 400)

    def test_a8_page_structure(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn('id="summary"', html)
        self.assertIn('aria-live="polite"', html)
        self.assertIn("<details", html)
        self.assertIn("Detalhes da análise", html)
        for category in CATEGORIES:
            self.assertIn(f'data-category="{category}"', html)
        self.assertNotIn("result-panel", html)


if __name__ == "__main__":
    unittest.main()

"""API do modo local com imagens: análise (etapa 1) e cálculo com a revisão (etapa 2)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as app_module  # noqa: E402
import visual  # noqa: E402
from images import png_bytes, upload  # noqa: E402
from screens import form_screen  # noqa: E402

STORY = "Como analista, quero cadastrar propostas. Ao enviar, consultar o Serasa e, se houver restrição, bloquear o envio."


class LocalVisualApiTest(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()
        self._key = os.environ.pop("GEMINI_API_KEY", None)

    def tearDown(self):
        os.environ.pop("BCP_DEFAULT_MODE", None)
        if self._key is not None:
            os.environ["GEMINI_API_KEY"] = self._key

    def classify(self, **payload):
        return self.client.post("/api/classificar", json={"story": STORY, **payload})

    @unittest.skipUnless(visual.available(), "dependências da análise visual local não instaladas")
    def test_a1_analyze_without_key(self):
        response = self.client.post("/api/imagens/analisar", data={"story": STORY, "images": [upload(form_screen(), "a.png")]},
                                    content_type="multipart/form-data")
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        screen = body["screens"][0]
        self.assertEqual(screen["status"], "analisada")
        self.assertTrue(screen["texts"])
        self.assertTrue(screen["elements"])
        for element in screen["elements"]:
            self.assertEqual(set(element) >= {"id", "type", "label", "origin", "confidence", "hints", "also_in", "mentioned_in_story", "type_in_story"}, True)
        self.assertTrue(body["limitations"])

    def test_analyze_requires_images(self):
        response = self.client.post("/api/imagens/analisar", data={"story": STORY}, content_type="multipart/form-data")
        self.assertEqual(response.status_code, 400)

    def test_a5_dependencies_missing(self):
        with mock.patch.object(visual, "available", return_value=False):
            response = self.client.post("/api/imagens/analisar", data={"images": [upload(png_bytes(), "a.png")]},
                                        content_type="multipart/form-data")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.get_json()["code"], "visual_unavailable")
            self.assertEqual(self.classify().status_code, 200)  # o cálculo por texto continua

    def test_images_in_local_mode_require_review_first(self):
        response = self.client.post("/api/classificar", data={"story": STORY, "mode": "local", "images": [upload(png_bytes(), "a.png")]},
                                    content_type="multipart/form-data")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "review_required")

    def review(self):
        return {"screens": [
            {"index": 1, "kind": "nova", "status": "analisada",
             "hints": ["Menção a sistema externo na tela: Serasa (indício para validação; não entra no cálculo)."],
             "limitations": [], "elements": [
                 {"type": "input", "label": f"Campo {i}", "include": True, "dynamic": False,
                  "hints": ["Possível campo obrigatório (asterisco no rótulo)."] if i == 0 else []} for i in range(6)
             ] + [{"type": "button", "label": "Descartado", "include": False, "dynamic": False}]},
            {"index": 2, "kind": "contexto", "status": "analisada", "hints": [], "limitations": [], "elements": [
                {"type": "table", "label": "Histórico", "include": True, "dynamic": True}]},
        ]}

    def test_a2_local_review_result(self):
        text_only = self.classify(mode="local").get_json()
        body = self.classify(mode="local", visual_review=self.review(), image_count=2).get_json()
        analysis = body["analysis"]
        self.assertEqual(body["source"], "local")
        self.assertEqual(analysis["mode"], "local_visual")
        self.assertEqual(analysis["images"], {"attached": 2, "analyzed": 2, "ignored": 0})
        self.assertIn(body["sizes"]["interface_elements"], ("L", "XL"))  # 6 campos confirmados (> 5)
        self.assertNotEqual(body["sizes"]["interface_elements"], text_only["sizes"]["interface_elements"])
        interface = analysis["dimensions"]["interface_elements"]
        self.assertEqual(interface["factors"][0]["fonte"], "Tela 1")
        self.assertIn("6 campos", interface["factors"][0]["descricao"])
        visual_section = analysis["visual"]
        self.assertIn("mudaram Elementos de interface", visual_section["contribution"])
        self.assertTrue(visual_section["limitations"])
        statuses = [e["status"] for e in visual_section["screens"][0]["elements"]]
        self.assertIn("descartado", statuses)
        self.assertEqual(visual_section["screens"][1]["kind_label"], "Apenas contexto")
        self.assertTrue(any("Serasa" in item for item in analysis["human_review"]))

    def test_r8_images_do_not_change_rules_or_boundaries(self):
        text_only = self.classify(mode="local").get_json()
        body = self.classify(mode="local", visual_review=self.review()).get_json()
        for category in ("business_rules", "boundaries"):
            self.assertEqual(body["sizes"][category], text_only["sizes"][category])
        factors = body["analysis"]["dimensions"]["business_rules"]["factors"]
        self.assertTrue(any("obrigatório" in f["descricao"] and f["tipo"] == "indicio" for f in factors))
        self.assertTrue(any("Serasa" in f["descricao"] and f["tipo"] == "indicio"
                            for f in body["analysis"]["dimensions"]["boundaries"]["factors"]))

    def test_context_screens_and_repeated_hints(self):
        hint = "Menção a sistema externo na tela: Serasa (indício para validação; não entra no cálculo)."
        review = {"screens": [
            {"index": 1, "kind": "nova", "hints": [hint], "elements": [{"type": "input", "label": "CPF", "include": True}]},
            {"index": 2, "kind": "alteracao", "hints": [hint], "elements": [{"type": "table", "label": "t", "include": True}]},
            {"index": 3, "kind": "contexto", "hints": [hint], "elements": [{"type": "input", "label": "CPF", "include": True}] * 4},
        ]}
        analysis = self.classify(mode="local", visual_review=review).get_json()["analysis"]
        self.assertIn("confirmou 2", analysis["visual"]["contribution"])
        self.assertIn("4 em telas de contexto não contam", analysis["visual"]["contribution"])
        serasa = [item for item in analysis["human_review"] if "Serasa" in item]
        self.assertEqual(serasa, [f"Telas 1 e 2: {hint}"])

    def test_invalid_review_rejected(self):
        response = self.classify(mode="local", visual_review="lixo")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["code"], "invalid_review")

    def test_local_is_default_even_with_key(self):
        os.environ["GEMINI_API_KEY"] = "chave-de-teste"
        with mock.patch.object(app_module, "_call_gemini", side_effect=AssertionError("não deveria chamar a IA")):
            body = self.classify().get_json()
        self.assertEqual(body["source"], "local")

    def test_default_mode_env(self):
        os.environ["BCP_DEFAULT_MODE"] = "inteligente"
        response = self.classify()
        self.assertEqual(response.status_code, 503)  # sem chave, o modo inteligente avisa
        self.assertTrue(response.get_json()["can_use_local"])

    def test_a4_options(self):
        options = self.client.get("/api/options").get_json()
        self.assertFalse(options["ai_available"])
        self.assertEqual(options["default_mode"], "local")
        self.assertEqual(options["visual_local_available"], visual.available())


if __name__ == "__main__":
    unittest.main()

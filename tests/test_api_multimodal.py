import logging
import os
import sys
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app as app_module  # noqa: E402
from images import GIF, JPEG, png_bytes, upload  # noqa: E402

STORY = "Como analista, quero uma nova tela de cadastro de propostas com validação de CPF e botão de enviar."
SECRET_NAME = "cliente-joao-silva-cpf.png"

AI_REPLY = {
    "business_rules": {"tamanho": "M", "justificativa": "CPF obrigatório com validação.",
                       "fatores": [{"descricao": "Validação de CPF", "tipo": "fato", "trecho": "validação de CPF", "fonte": "texto"}]},
    "interface_elements": {"tamanho": "S", "justificativa": "Tela nova com poucos campos.",
                           "fatores": [{"descricao": "Formulário de cadastro", "tipo": "fato", "trecho": "", "fonte": "Tela 1"}]},
    "boundaries": {"tamanho": "XS", "justificativa": "Sem integração.", "fatores": []},
    "analise_visual": {
        "telas": [
            {"tela": 1, "classificacao": "nova", "resumo": "Formulário de cadastro.", "elementos": [
                {"nome": "Campo CPF", "dimensao": "interface_elements", "tipo": "fato", "no_escopo": True}]},
            {"tela": 2, "classificacao": "nova", "resumo": "Mesmo formulário, estado de erro.", "elementos": [
                {"nome": "Campo CPF", "dimensao": "interface_elements", "tipo": "fato", "no_escopo": True}]},
        ],
        "contribuicao": "As telas confirmam um formulário novo com o campo CPF.",
        "divergencias": [],
        "confianca": "alta",
        "validacao_humana": [],
    },
}


class MultimodalApiTest(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()
        self._key = os.environ.pop("GEMINI_API_KEY", None)
        self._call = app_module._call_gemini
        self.calls = []

    def tearDown(self):
        app_module._call_gemini = self._call
        os.environ.pop("GEMINI_API_KEY", None)
        if self._key is not None:
            os.environ["GEMINI_API_KEY"] = self._key

    def post(self, images=(), **fields):
        data = {"story": STORY, "mode": "inteligente", **fields}  # fluxo multimodal com IA
        if images:
            data["images"] = list(images)
        return self.client.post("/api/classificar", data=data, content_type="multipart/form-data")

    def fake_ai(self, reply=AI_REPLY):
        os.environ["GEMINI_API_KEY"] = "chave-de-teste"

        def call(api_key, system, parts, timeout=30):
            self.calls.append({"system": system, "parts": parts, "timeout": timeout})
            return reply

        app_module._call_gemini = call

    def test_a9_multipart_without_images_keeps_text_flow(self):
        body = self.post(mode="local").get_json()
        self.assertEqual(body["source"], "local")
        self.assertEqual(body["analysis"]["mode"], "textual")
        self.assertEqual(body["analysis"]["images"]["attached"], 0)

    def test_a10_intelligent_mode_without_key_points_to_local(self):
        response = self.post([upload(png_bytes(), "a.png")])
        self.assertEqual(response.status_code, 503)
        body = response.get_json()
        self.assertEqual(body["code"], "ai_unavailable")
        self.assertTrue(body["can_use_local"])
        self.assertFalse(body["can_retry"])
        self.assertNotIn("analysis", body)

    def test_a11_ai_failure_with_images_does_not_fall_back(self):
        os.environ["GEMINI_API_KEY"] = "chave-de-teste"
        for error in (urllib.error.URLError("sem rede"), TimeoutError(), ValueError("json inválido")):
            def failing(*args, error=error):
                raise error

            app_module._call_gemini = failing
            with self.subTest(error=type(error).__name__):
                response = self.post([upload(png_bytes(), "a.png")])
                self.assertEqual(response.status_code, 502)
                self.assertEqual(response.get_json()["code"], "ai_failed")

    def test_a12_text_only_ignores_images(self):
        response = self.post([upload(png_bytes(), "a.png"), upload(JPEG, "b.jpg", "image/jpeg")], text_only="1", mode="local")
        self.assertEqual(response.status_code, 200)
        analysis = response.get_json()["analysis"]
        self.assertEqual(analysis["mode"], "textual")
        self.assertEqual(analysis["images"], {"attached": 2, "analyzed": 0, "ignored": 2})
        self.assertIn("não foram analisadas", analysis["human_review"][0])

    def test_text_only_with_count_and_no_files(self):
        analysis = self.post(text_only="1", image_count="3", mode="local").get_json()["analysis"]
        self.assertEqual(analysis["images"], {"attached": 3, "analyzed": 0, "ignored": 3})
        self.assertEqual(self.post(text_only="1", image_count="99", mode="local").get_json()["analysis"]["images"]["ignored"], 6)
        self.assertEqual(self.post(text_only="1", image_count="x", mode="local").get_json()["analysis"]["images"]["ignored"], 0)

    def test_a13_multimodal_result(self):
        self.fake_ai()
        response = self.post([upload(png_bytes(), "a.png"), upload(JPEG, "b.jpg", "image/jpeg")])
        self.assertEqual(response.status_code, 200)
        body = response.get_json()
        analysis = body["analysis"]
        self.assertEqual(body["source"], "ia")
        self.assertEqual(analysis["mode"], "multimodal")
        self.assertEqual(analysis["images"], {"attached": 2, "analyzed": 2, "ignored": 0})
        self.assertEqual(body["sizes"], {"business_rules": "M", "interface_elements": "S", "boundaries": "XS"})
        self.assertEqual(body["total"], 3 + 2 + 1)
        self.assertEqual(analysis["visual"]["interface_elements"][0]["screens"], [1, 2])
        self.assertEqual(analysis["visual"]["screens"][0]["kind_label"], "Tela nova")
        self.assertEqual(analysis["dimensions"]["interface_elements"]["factors"][0]["fonte"], "Tela 1")
        self.assertEqual(self.calls[0]["timeout"], 60)
        inline = [part for part in self.calls[0]["parts"] if "inline_data" in part]
        self.assertEqual(len(inline), 2)

    def test_invalid_upload_rejected_before_ai(self):
        self.fake_ai()
        response = self.post([upload(png_bytes(), "ok.png"), upload(GIF, "anim.gif", "image/gif")])
        self.assertEqual(response.status_code, 400)
        body = response.get_json()
        self.assertEqual(body["code"], "invalid_upload")
        self.assertEqual(body["files"][0]["name"], "anim.gif")
        self.assertEqual(self.calls, [])

    def test_seventh_image_rejected(self):
        self.fake_ai()
        response = self.post([upload(png_bytes(), f"t{i}.png") for i in range(7)])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.calls, [])

    def test_u9_request_too_large(self):
        original = app_module.app.config["MAX_CONTENT_LENGTH"]
        app_module.app.config["MAX_CONTENT_LENGTH"] = 1024
        try:
            response = self.post([upload(png_bytes() + b"\x00" * 4096, "a.png")])
        finally:
            app_module.app.config["MAX_CONTENT_LENGTH"] = original
        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.get_json()["code"], "payload_too_large")

    def test_a14_logs_have_no_sensitive_data(self):
        os.environ["GEMINI_API_KEY"] = "chave-de-teste"

        def failing(*args):
            raise urllib.error.URLError(f"falha com {SECRET_NAME}")

        app_module._call_gemini = failing
        with self.assertLogs(app_module.app.logger, level=logging.DEBUG) as captured:
            self.post([upload(png_bytes(), SECRET_NAME)])
        output = "\n".join(captured.output)
        self.assertIn("1 imagens", output)
        self.assertNotIn("joao", output)
        self.assertNotIn("CPF", output)
        self.assertNotIn("iVBOR", output)  # início do PNG em base64

    def test_a15_options_expose_upload_limits(self):
        upload_options = self.client.get("/api/options").get_json()["upload"]
        self.assertEqual(upload_options["max_images"], 6)
        self.assertEqual(upload_options["max_image_mb"], 5)
        self.assertEqual(upload_options["accepted"], ["image/png", "image/jpeg", "image/webp"])

    def test_a16_page_has_upload_area(self):
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("Telas e protótipos", html)
        self.assertRegex(html, r'<input id="image-input"[^>]*type="file"[^>]*multiple[^>]*accept="image/png,image/jpeg,image/webp')
        self.assertIn('id="attachments-counter"', html)
        self.assertIn("Por exigência da LGPD e das regras de compliance", html)
        self.assertIn('name="analysis-mode" value="local" checked', html)
        self.assertIn('id="review-panel"', html)
        self.assertIn('<dialog id="image-dialog"', html)
        self.assertIn("Evidências da análise visual", html)
        self.assertIn("Calcular só com o texto", html)
        self.assertIn("attachments.js", html)
        # A área fica entre a descrição e o botão.
        self.assertLess(html.index('id="story-description"'), html.index('id="attachments"'))
        self.assertLess(html.index('id="attachments"'), html.index('id="classify-button"'))

    def test_missing_dimension_in_ai_reply_fails_cleanly(self):
        self.fake_ai({"business_rules": AI_REPLY["business_rules"], "analise_visual": AI_REPLY["analise_visual"]})
        response = self.post([upload(png_bytes(), "a.png")])
        self.assertEqual(response.status_code, 502)


if __name__ == "__main__":
    unittest.main()

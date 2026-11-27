"""Congela o corpo enviado ao Gemini no fluxo só-texto (G2)."""
import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402

VALID_RESPONSE = {
    "business_rules": {"tamanho": "M", "justificativa": "Há uma decisão.", "fatores": []},
    "interface_elements": {"tamanho": "XS", "justificativa": "Tela existente.", "fatores": []},
    "boundaries": {"tamanho": "S", "justificativa": "Usa impressora.", "fatores": []},
}


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def gemini_reply(payload):
    body = {"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]}
    return FakeResponse(json.dumps(body).encode("utf-8"))


class TextOnlyGeminiRequestTest(unittest.TestCase):
    def setUp(self):
        os.environ["GEMINI_API_KEY"] = "chave-de-teste"
        self.client = app_module.app.test_client()

    def tearDown(self):
        os.environ.pop("GEMINI_API_KEY", None)

    def test_g2_text_only_body_is_unchanged(self):
        captured = {}

        def fake_urlopen(request, timeout):
            captured["body"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            captured["headers"] = dict(request.header_items())
            return gemini_reply(VALID_RESPONSE)

        story = "Ao finalizar o pedido, imprimir a etiqueta. Se o pedido for urgente, destacar."
        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            response = self.client.post("/api/classificar", json={"story": story, "mode": "inteligente"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["source"], "ia")
        body = captured["body"]
        self.assertEqual(set(body), {"systemInstruction", "contents", "generationConfig"})
        self.assertEqual(len(body["contents"]), 1)
        parts = body["contents"][0]["parts"]
        self.assertEqual(len(parts), 1)
        self.assertEqual(set(parts[0]), {"text"})
        self.assertIn(story, parts[0]["text"])
        self.assertEqual(body["generationConfig"], {"temperature": 0.1, "responseMimeType": "application/json"})
        self.assertEqual(captured["timeout"], 30)
        self.assertEqual(captured["headers"].get("X-goog-api-key"), "chave-de-teste")


if __name__ == "__main__":
    unittest.main()

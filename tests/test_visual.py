"""Análise visual local: pré-processamento, segurança, detecção, OCR e combinação com a história."""
import io
import logging
import os
import re
import socket
import sys
import tempfile
import unicodedata
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import visual  # noqa: E402
from local_classifier import analyze_locally  # noqa: E402
from screens import FORM_WORDS, form_screen, image_entry, panel_screen, table_screen  # noqa: E402
from visual import merge  # noqa: E402

AVAILABLE = visual.available()
SKIP = "dependências da análise visual local não instaladas"


def norm(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


@unittest.skipUnless(AVAILABLE, SKIP)
class PreprocessTest(unittest.TestCase):
    def test_p1_decodes_and_reduces(self):
        from PIL import Image

        from visual import preprocess

        buffer = io.BytesIO()
        Image.new("RGB", (3200, 1000), "white").save(buffer, "JPEG")
        bgr, info = preprocess.load(buffer.getvalue())
        self.assertEqual(bgr.shape, (500, 1600, 3))
        self.assertTrue(info["reduced"])
        self.assertEqual(info["original"], (3200, 1000))

    def test_p1_transparent_png_gets_white_background(self):
        from PIL import Image

        from visual import preprocess

        buffer = io.BytesIO()
        Image.new("RGBA", (50, 40), (0, 0, 0, 0)).save(buffer, "PNG")
        bgr, _ = preprocess.load(buffer.getvalue())
        self.assertEqual(int(bgr.mean()), 255)

    def test_p2_pixel_bomb_rejected_before_decoding(self):
        from PIL import Image

        from visual import preprocess

        buffer = io.BytesIO()
        Image.new("1", (8000, 6000)).save(buffer, "PNG")  # 48 MP, poucos bytes
        with self.assertRaises(preprocess.PreprocessError) as context:
            preprocess.load(buffer.getvalue())
        self.assertIn("40 megapixels", str(context.exception))

    def test_p3_corrupted_image_becomes_limitation(self):
        corrupted = form_screen()[:200]  # assinatura PNG válida, conteúdo truncado
        result = visual.analyze([image_entry(1, corrupted), image_entry(2, panel_screen())])
        first, second = result["screens"]
        self.assertEqual(first["status"], "nao_analisada")
        self.assertIn("corrompido", first["limitations"][0])
        self.assertEqual(second["status"], "analisada")


@unittest.skipUnless(AVAILABLE, SKIP)
class LocalAnalysisTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.form = visual.analyze([image_entry(1, form_screen())], "Quero um formulário com o campo CPF.")["screens"][0]
        cls.table = visual.analyze([image_entry(1, table_screen())])["screens"][0]
        cls.panel = visual.analyze([image_entry(1, panel_screen())])["screens"][0]

    def of_type(self, screen, kind):
        return [element for element in screen["elements"] if element["type"] == kind]

    def test_d1_form_fields_with_labels(self):
        labels = {norm(e["label"]) for e in self.of_type(self.form, "input")}
        self.assertGreaterEqual(len(labels & {"cpf", "nome completo", "valor solicitado"}), 3)

    def test_d2_filled_button(self):
        self.assertIn("enviar proposta", {norm(e["label"]) for e in self.of_type(self.form, "button")})

    def test_d3_table(self):
        tables = self.of_type(self.table, "table")
        self.assertEqual(len(tables), 1)
        self.assertIn("colunas", tables[0]["label"])

    def test_d4_required_hint(self):
        hinted = {norm(e["label"]) for e in self.of_type(self.form, "input") if e["hints"]}
        self.assertTrue({"cpf", "nome completo"} <= hinted)

    def test_d5_external_system_is_only_a_hint(self):
        self.assertTrue(any("Serasa" in hint for hint in self.form["hints"]))
        self.assertFalse(any("serasa" in norm(e["label"]) and e["type"] not in ("message", "other") for e in self.form["elements"]))

    def test_d6_bordered_panel_is_not_a_table(self):
        self.assertEqual(self.of_type(self.panel, "table"), [])

    def test_d7_closed_letters_are_not_checkboxes(self):
        self.assertEqual(self.of_type(self.panel, "checkbox"), [])

    def test_d8_ocr_word_recall(self):
        read = {w for t in self.form["texts"] for w in re.findall(r"\w+", norm(t["text"]))}
        expected = {norm(w) for w in FORM_WORDS}
        self.assertGreaterEqual(len(expected & read) / len(expected), 0.9)

    def test_annotations(self):
        cpf = next(e for e in self.of_type(self.form, "input") if norm(e["label"]) == "cpf")
        self.assertTrue(cpf["mentioned_in_story"])
        self.assertEqual(cpf["id"], "t1-" + cpf["id"].split("-")[1])
        self.assertNotIn("box", cpf)

    def test_elements_seen_in_two_screens_are_linked(self):
        result = visual.analyze([image_entry(1, form_screen()), image_entry(2, form_screen())])
        cpf = next(e for e in result["screens"][0]["elements"] if norm(e["label"]) == "cpf")
        self.assertEqual(cpf["also_in"], [2])


@unittest.skipUnless(AVAILABLE, SKIP)
class SecurityTest(unittest.TestCase):
    def test_p4_no_network_during_local_analysis(self):
        from visual import ocr

        def refuse(*args, **kwargs):
            raise AssertionError("tentativa de acesso à rede durante a análise local")

        with mock.patch.object(ocr, "_engine", None), mock.patch.object(socket.socket, "connect", refuse), \
                mock.patch.object(socket, "create_connection", refuse):
            result = visual.analyze([image_entry(1, form_screen())])
        self.assertEqual(result["screens"][0]["status"], "analisada")

    def test_unexpected_error_affects_only_that_screen(self):
        from visual import components

        original = components.detect
        calls = {"n": 0}

        def flaky(bgr, texts):
            calls["n"] += 1
            if calls["n"] == 1:
                raise RuntimeError("falha simulada do OpenCV")
            return original(bgr, texts)

        with mock.patch.object(components, "detect", flaky):
            result = visual.analyze([image_entry(1, form_screen()), image_entry(2, form_screen())])
        self.assertEqual([s["status"] for s in result["screens"]], ["nao_analisada", "analisada"])
        self.assertIn("erro inesperado", result["screens"][0]["limitations"][0])

    def test_p5_logs_have_no_extracted_content(self):
        with self.assertLogs(level=logging.DEBUG) as captured:
            logging.getLogger().debug("início")  # garante ao menos um registro
            visual.analyze([image_entry(1, form_screen(), name="cliente-maria-cpf.png")])
        output = "\n".join(captured.output)
        for secret in ("Serasa", "Cadastro", "maria", "Enviar proposta", "CPF"):
            self.assertNotIn(secret, output)

    def test_p6_no_files_written(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(tempfile, "tempdir", folder):
                visual.analyze([image_entry(1, form_screen())])
            self.assertEqual(os.listdir(folder), [])


STORY = "Como analista, quero uma tela com campos de cadastro e uma tabela de propostas."


def review(*screens):
    return {"screens": [
        {"index": i, "kind": kind, "elements": [
            {"type": t, "label": label, "include": include, "dynamic": dynamic, "hints": []}
            for t, label, include, dynamic in elements
        ]} for i, (kind, elements) in enumerate(screens, start=1)
    ]}


def apply(story, raw_review):
    engine = analyze_locally(story)
    clean, error = merge.sanitize_review(raw_review)
    assert error is None, error
    return engine["interface_elements"], merge.apply_review(engine["interface_elements"], clean)


class ReviewMergeTest(unittest.TestCase):
    def test_r1_table_in_text_and_image_counts_once(self):
        before, after = apply(STORY, review(("alteracao", [("table", "Propostas", True, False)])))
        self.assertEqual(after["visual"]["combined_counts"]["table"], 1)
        self.assertEqual(after["indicators"][0]["value"], before["indicators"][0]["value"])

    def test_r2_more_fields_in_images_raise_count(self):
        fields = [("input", f"Campo {i}", True, False) for i in range(6)]
        _, after = apply(STORY, review(("alteracao", fields)))
        self.assertEqual(after["visual"]["combined_counts"]["input"], 6)
        self.assertIn(after["size"], ("L", "XL"))

    def test_r3_same_field_in_two_screens_counts_once(self):
        _, after = apply(STORY, review(("alteracao", [("input", "CPF", True, False)]), ("alteracao", [("input", "cpf", True, False)])))
        self.assertEqual(after["visual"]["visual_counts"]["input"], 1)
        self.assertEqual(after["visual"]["confirmed"][0]["screens"], [1, 2])

    def test_r4_context_screen_does_not_count(self):
        fields = [("input", f"Campo {i}", True, False) for i in range(8)]
        before, after = apply(STORY, review(("contexto", fields)))
        self.assertEqual(after["size"], before["size"])
        self.assertEqual(after["visual"]["confirmed"], [])

    def test_r5_ignored_elements_do_not_count(self):
        fields = [("input", f"Campo {i}", False, False) for i in range(8)]
        before, after = apply(STORY, review(("alteracao", fields)))
        self.assertEqual(after["size"], before["size"])

    def test_r6_dynamic_only_when_marked(self):
        _, unmarked = apply("Quero alterar o texto do rodapé da página inicial.", review(("alteracao", [("table", "Itens", True, False)])))
        _, marked = apply("Quero alterar o texto do rodapé da página inicial.", review(("alteracao", [("table", "Itens", True, True)])))
        self.assertEqual(unmarked["size"], "XS")
        self.assertEqual(marked["size"], "M")

    def test_r7_new_screen(self):
        _, after = apply("Quero alterar o texto do rodapé da página inicial.", review(("nova", [("input", "Nome", True, False)])))
        self.assertEqual(after["size"], "S")
        self.assertEqual(after["visual"]["new_screens"], [1])

    def test_r9_invalid_review_is_normalized_or_rejected(self):
        clean, error = merge.sanitize_review({"screens": [
            {"index": 1, "kind": "qualquer", "elements": [{"type": "foguete", "label": "x" * 500, "include": "sim", "dynamic": 1}]},
            {"index": 1, "kind": "nova", "elements": []},
            {"index": 99, "elements": []},
            "lixo",
        ]})
        self.assertIsNone(error)
        self.assertEqual(len(clean["screens"]), 1)
        element = clean["screens"][0]["elements"][0]
        self.assertEqual(clean["screens"][0]["kind"], "alteracao")
        self.assertEqual(element["type"], "other")
        self.assertEqual(len(element["label"]), 80)
        self.assertFalse(element["include"])
        self.assertFalse(element["dynamic"])

        too_many = {"screens": [{"index": 1, "elements": [{"type": "input", "label": str(i)} for i in range(61)]}]}
        self.assertIsNotNone(merge.sanitize_review(too_many)[1])
        self.assertIsNotNone(merge.sanitize_review("não é objeto")[1])

    def test_without_review_text_result_is_unchanged(self):
        before, after = apply(STORY, review())
        self.assertEqual(after["size"], before["size"])

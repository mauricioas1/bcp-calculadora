import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fixtures import STORIES  # noqa: E402
from local_classifier import analyze_locally, classify_locally  # noqa: E402

CATEGORIES = ("business_rules", "interface_elements", "boundaries")
POINTS = {"XS": 1, "S": 2, "M": 3, "L": 5, "XL": 8}

# Gravado com o motor ANTES da refatoração (Fase 0). Não altere sem aprovação da regra de classificação.
BASELINE = {
    "sem_evidencia": ("XS", "XS", "XS", 3),
    "checkout_pix": ("M", "XS", "L", 9),
    "impressora": ("XS", "XS", "S", 4),
    "credito_completo": ("XL", "L", "L", 18),
    "multi_sistemas": ("M", "XS", "XL", 12),
    "so_interface": ("XS", "S", "XS", 4),
    "acentuado": ("L", "XS", "XS", 7),
    "sincronizacao": ("XS", "XS", "M", 5),
}


class SizesUnchangedTest(unittest.TestCase):
    def test_r1_sizes_and_total_match_baseline(self):
        for name, expected in BASELINE.items():
            with self.subTest(story=name):
                result = classify_locally(STORIES[name])
                sizes = tuple(result[category]["tamanho"] for category in CATEGORIES)
                self.assertEqual(sizes, expected[:3])
                self.assertEqual(sum(POINTS[size] for size in sizes), expected[3])

    def test_r2_classify_locally_keeps_format(self):
        result = classify_locally(STORIES["checkout_pix"])
        self.assertEqual(set(result), set(CATEGORIES))
        for item in result.values():
            self.assertEqual(set(item), {"tamanho", "justificativa"})
            self.assertTrue(item["justificativa"])

    def test_r3_descriptive_patterns_do_not_change_size(self):
        # Só termos descritivos (erro, falha, fluxo alternativo): nenhum deles pode mover o tamanho.
        story = "Exibir aviso de erro em falha de conexão; do contrário, seguir normalmente com o atendimento."
        result = analyze_locally(story)
        self.assertIn("exception", result["business_rules"]["signals"])
        self.assertIn("alternative_flow", result["business_rules"]["signals"])
        self.assertEqual(result["business_rules"]["size"], "XS")
        indicator_keys = {indicator["key"] for indicator in result["business_rules"]["indicators"]}
        self.assertNotIn("exception", indicator_keys)
        self.assertNotIn("alternative_flow", indicator_keys)

    def test_r4_positions_point_to_original_text_with_accents(self):
        story = STORIES["acentuado"]
        signals = analyze_locally(story)["business_rules"]["signals"]
        for group in signals.values():
            for match in group["matches"]:
                original = story[match["start"]:match["end"]]
                self.assertEqual(len(original), len(match["term"]))
        decision_terms = [story[m["start"]:m["end"]] for m in signals["decision"]["matches"]]
        self.assertIn("condição", [term.lower() for term in decision_terms])


if __name__ == "__main__":
    unittest.main()

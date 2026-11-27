import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from explanation import (  # noqa: E402
    CATEGORIES,
    LEVELS,
    build_analysis,
    build_summary,
    distribution,
    extract_snippet,
    main_dimensions,
    sanitize_ai_factors,
)
from fixtures import STORIES  # noqa: E402
from local_classifier import analyze_locally  # noqa: E402

POINTS = {"XS": 1, "S": 2, "M": 3, "L": 5, "XL": 8}
COUNT_LANGUAGE = re.compile(r"\d+\s*(?:indício|ocorrência|termo)|Encontrado:", re.IGNORECASE)


def values_of(business_rules, interface_elements, boundaries):
    return {"business_rules": business_rules, "interface_elements": interface_elements, "boundaries": boundaries}


def local_analysis(story):
    engine = analyze_locally(story)
    sizes = {category: engine[category]["size"] for category in CATEGORIES}
    values = {category: POINTS[size] for category, size in sizes.items()}
    criteria = {category: f"critério {sizes[category]}" for category in CATEGORIES}
    return build_analysis(story, sizes, values, sum(values.values()), criteria, "local", engine)


class DistributionTest(unittest.TestCase):
    def test_e1_largest_remainder(self):
        result = distribution(values_of(1, 2, 5))
        self.assertEqual(sum(result.values()), 100)
        self.assertEqual(result, values_of(13, 25, 62))

    def test_e2_thirds_sum_100(self):
        result = distribution(values_of(1, 1, 1))
        self.assertEqual(sum(result.values()), 100)
        self.assertEqual(sorted(result.values()), [33, 33, 34])

    def test_sum_is_100_for_every_combination(self):
        for a in POINTS.values():
            for b in POINTS.values():
                for c in POINTS.values():
                    self.assertEqual(sum(distribution(values_of(a, b, c)).values()), 100)


class MainDimensionTest(unittest.TestCase):
    def test_e3_single_main(self):
        self.assertEqual(main_dimensions(values_of(3, 2, 5)), ["boundaries"])

    def test_e4_tie_mentions_both(self):
        values = values_of(5, 2, 5)
        self.assertEqual(main_dimensions(values), ["business_rules", "boundaries"])
        sizes = {"business_rules": "L", "interface_elements": "S", "boundaries": "L"}
        text = build_summary(sizes, values, 12, {})["text"]
        self.assertIn("Regras de negócio", text)
        self.assertIn("Integrações e fronteiras", text)

    def test_tie_shows_each_real_percentage(self):
        values = values_of(5, 5, 3)
        sizes = {"business_rules": "L", "interface_elements": "L", "boundaries": "M"}
        percents = distribution(values)
        text = build_summary(sizes, values, 13, {})["text"]
        self.assertNotIn("cada)", text)
        self.assertIn(f"Regras de negócio ({percents['business_rules']}%)", text)
        self.assertIn(f"Elementos de interface ({percents['interface_elements']}%)", text)

    def test_e5_all_equal(self):
        sizes = {category: "M" for category in CATEGORIES}
        text = build_summary(sizes, values_of(3, 3, 3), 9, {})["text"]
        self.assertIn("distribuída igualmente", text)

    def test_single_main_mentions_size_and_level(self):
        sizes = {"business_rules": "M", "interface_elements": "XS", "boundaries": "L"}
        text = build_summary(sizes, values_of(3, 1, 5), 9, {})["text"]
        self.assertIn("Integrações e fronteiras (56%)", text)
        self.assertIn("L — complexidade alta", text)


class LevelsTest(unittest.TestCase):
    def test_e6_levels(self):
        self.assertEqual(LEVELS, {
            "XS": "complexidade mínima",
            "S": "complexidade baixa",
            "M": "complexidade moderada",
            "L": "complexidade alta",
            "XL": "complexidade muito alta",
        })


class FactorsTest(unittest.TestCase):
    def test_e7_types_and_limit(self):
        for name, story in STORIES.items():
            for category, dimension in local_analysis(story)["dimensions"].items():
                with self.subTest(story=name, dimension=category):
                    self.assertLessEqual(len(dimension["factors"]), 4)
                    for factor in dimension["factors"]:
                        self.assertIn(factor["tipo"], ("fato", "indicio", "inferencia"))
                        self.assertTrue(factor["descricao"])

    def test_e8_snippets_are_literal_substrings(self):
        for name, story in STORIES.items():
            for category, dimension in local_analysis(story)["dimensions"].items():
                for factor in dimension["factors"]:
                    with self.subTest(story=name, dimension=category, factor=factor["descricao"]):
                        if factor["trecho"]:
                            self.assertIn(factor["trecho"], story)
                        else:
                            self.assertEqual(factor["tipo"], "inferencia")

    def test_e9_main_view_has_no_term_counts(self):
        for name, story in STORIES.items():
            analysis = local_analysis(story)
            texts = [analysis["summary"]["text"]]
            for dimension in analysis["dimensions"].values():
                texts.append(dimension["justification"])
                texts.extend(factor["descricao"] for factor in dimension["factors"])
            for text in texts:
                with self.subTest(story=name, text=text):
                    self.assertIsNone(COUNT_LANGUAGE.search(text))

    def test_e10_no_evidence_message(self):
        analysis = local_analysis(STORIES["sem_evidencia"])
        for dimension in analysis["dimensions"].values():
            self.assertTrue(dimension["no_evidence"])
            self.assertIn("falta de evidência", dimension["justification"])
        self.assertIn("Faltam informações", analysis["summary"]["text"])

    def test_weak_evidence_message_matches_dimension(self):
        story = "Permitir filtrar e consultar o histórico do pedido pelo número informado."
        dimensions = local_analysis(story)["dimensions"]
        interface = dimensions["interface_elements"]
        self.assertEqual(interface["size"], "XS")
        self.assertIn("interface", interface["justification"])
        self.assertNotIn("regras", interface["justification"])
        boundaries = dimensions["boundaries"]
        self.assertIn("integração", boundaries["justification"])
        self.assertNotIn("regras", boundaries["justification"])

    def test_e11_justifications_are_individual(self):
        for name, story in STORIES.items():
            justifications = [d["justification"] for d in local_analysis(story)["dimensions"].values()]
            with self.subTest(story=name):
                self.assertEqual(len(set(justifications)), 3)

    def test_e12_ai_factors_are_sanitized(self):
        story = "Ao confirmar o pedido, integrar com o SAP para baixar o estoque."
        factors = sanitize_ai_factors([
            {"descricao": "Integração com o SAP", "tipo": "fato", "trecho": "integrar com o SAP"},
            {"descricao": "Inventado", "tipo": "fato", "trecho": "consultar a Receita Federal"},
            {"descricao": "Tipo estranho", "tipo": "certeza", "trecho": ""},
            {"descricao": "", "tipo": "fato", "trecho": ""},
            "não é um dicionário",
        ], story)
        self.assertEqual(len(factors), 3)
        by_description = {factor["descricao"]: factor for factor in factors}
        self.assertEqual(by_description["Integração com o SAP"]["tipo"], "fato")
        self.assertEqual(by_description["Inventado"]["trecho"], "")
        self.assertEqual(by_description["Inventado"]["tipo"], "indicio")
        self.assertEqual(by_description["Tipo estranho"]["tipo"], "indicio")
        self.assertEqual(sanitize_ai_factors(None, story), [])

    def test_e13_technical_details(self):
        dimension = local_analysis(STORIES["credito_completo"])["dimensions"]["boundaries"]
        technical = dimension["technical"]
        self.assertEqual(technical["engine"], "local")
        self.assertIn("sap", technical["keywords"])
        self.assertTrue(technical["indicators"])
        self.assertIn("→", technical["rule"])
        self.assertTrue(technical["evidence"])
        self.assertIn("Encontrado:", technical["justification"])
        self.assertTrue(dimension["criterion"])


class SnippetTest(unittest.TestCase):
    def test_sentence_around_match(self):
        story = "Primeira frase. Se o cupom vencer, avisar. Última frase."
        start = story.index("cupom")
        self.assertEqual(extract_snippet(story, start, start + 5), "Se o cupom vencer, avisar")

    def test_list_marker_removed(self):
        story = "Fluxo:\n2. Se o valor for alto, encaminhar\n3. Fim"
        start = story.index("Se o")
        self.assertEqual(extract_snippet(story, start, start + 4), "Se o valor for alto, encaminhar")

    def test_long_sentence_is_trimmed(self):
        story = "palavra " * 60 + "SAP " + "palavra " * 60
        start = story.index("SAP")
        snippet = extract_snippet(story, start, start + 3)
        self.assertLessEqual(len(snippet), 140)
        self.assertIn("SAP", snippet)
        self.assertIn(snippet, story)


if __name__ == "__main__":
    unittest.main()

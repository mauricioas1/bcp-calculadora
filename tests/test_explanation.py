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
    build_objective,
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


class SplitSuggestionTest(unittest.TestCase):
    def test_small_story_is_not_split(self):
        analysis = local_analysis("Como usuário, quero ver meu saldo na tela inicial do aplicativo.")
        self.assertEqual(analysis["split_suggestion"], {"recommended": False, "reasons": [], "how": []})

    def test_far_above_xl_interface_recommends_split(self):
        story = "Como gestor, quero uma tela nova com " + ", ".join(["campo"] * 25) + " e botão salvar."
        suggestion = local_analysis(story)["split_suggestion"]
        self.assertTrue(suggestion["recommended"])
        self.assertTrue(any("elementos de interface" in reason for reason in suggestion["reasons"]))
        self.assertTrue(any("por tela" in tip for tip in suggestion["how"]))

    def test_barely_xl_interface_is_not_split(self):
        story = "Como gestor, quero uma tela nova com " + ", ".join(["campo"] * 11) + "."
        analysis = local_analysis(story)
        self.assertEqual(analysis["dimensions"]["interface_elements"]["size"], "XL")
        self.assertFalse(analysis["split_suggestion"]["recommended"])

    def test_two_xl_dimensions_recommend_split_in_ai_mode(self):
        sizes = {"business_rules": "XL", "interface_elements": "XL", "boundaries": "M"}
        engine = {c: {"tamanho": s, "justificativa": "j"} for c, s in sizes.items()}
        values = {c: POINTS[s] for c, s in sizes.items()}
        criteria = {c: "critério" for c in CATEGORIES}
        story = "Como cliente, quero uma história grande para testar."
        suggestion = build_analysis(story, sizes, values, sum(values.values()), criteria, "ia", engine)["split_suggestion"]
        self.assertTrue(suggestion["recommended"])
        self.assertIn("2 dimensões no tamanho máximo", suggestion["reasons"][0])
        self.assertEqual(len(suggestion["how"]), 2)


def objective_of(story):
    return build_objective(analyze_locally(story))


class ObjectiveTest(unittest.TestCase):
    def test_user_story_format(self):
        objective = objective_of(STORIES["credito_completo"])
        self.assertEqual(objective["text"], "Entregar uma nova tela de aprovação de crédito.")
        self.assertEqual(objective["persona"], "Gerente")
        self.assertIn("integração com SAP e Serasa", objective["scope"])
        self.assertIn("Como…, quero…", objective["source"])

    def test_benefit_only_when_para_is_followed_by_verb(self):
        objective = objective_of("Como vendedor, quero exportar o relatório de vendas em Excel para agilizar o fechamento do mês.")
        self.assertEqual(objective["text"], "Exportar o relatório de vendas em Excel.")
        self.assertEqual(objective["benefit"], "Para agilizar o fechamento do mês")
        objective = objective_of(STORIES["sem_evidencia"])
        self.assertIsNone(objective["benefit"])
        self.assertEqual(objective["text"], "Alterar o texto do rodapé do site para o novo endereço da empresa.")

    def test_without_user_story_format_uses_first_sentence(self):
        objective = objective_of(STORIES["acentuado"])
        self.assertEqual(objective["text"], "Ao salvar o cadastro, a aplicação valida o CPF.")
        self.assertIsNone(objective["persona"])
        self.assertIn("primeira frase", objective["source"])

    def test_scope_mentions_device_and_dedupes_terms(self):
        self.assertEqual(objective_of(STORIES["impressora"])["scope"], ["dispositivo físico (impressora, código de barras)"])
        rules = objective_of(STORIES["acentuado"])["scope"][0]
        self.assertEqual(rules.lower().count("valida,"), 1)
        self.assertNotIn("válida", rules)

    def test_long_text_is_shortened(self):
        objective = objective_of("Como cliente, quero " + "consultar o pedido " * 40)
        self.assertLessEqual(len(objective["text"]), 225)
        self.assertTrue(objective["text"].endswith("…."))

    def test_objective_is_part_of_api_result(self):
        import app as app_module
        body = app_module.app.test_client().post("/api/classificar", json={"story": STORIES["checkout_pix"]}).get_json()
        self.assertEqual(body["analysis"]["objective"]["persona"], "Cliente")
        self.assertTrue(body["analysis"]["objective"]["text"].startswith("Entregar um checkout"))


class ObjectiveSectionTest(unittest.TestCase):
    STORY = (
        "Checkout com PIX\n"
        "Informações principais\n"
        "Permitir que o cliente pague via PIX no checkout.\n"
        "Reduzir o abandono de carrinho.\n\n"
        "1. Contexto\n"
        "Hoje o checkout só aceita boleto e cartão. Se o pagamento falhar, exibir mensagem de erro."
    )

    def test_uses_only_text_between_headings(self):
        objective = objective_of(self.STORY)
        self.assertEqual(objective["text"], "Permitir que o cliente pague via PIX no checkout.\nReduzir o abandono de carrinho.")
        self.assertEqual(objective["kind"], "secao")
        self.assertEqual(objective["scope"], [])
        self.assertIsNone(objective["persona"])

    def test_heading_variations(self):
        from explanation import objective_section
        self.assertEqual(objective_section("## INFORMAÇÕES PRINCIPAIS:\n  Objetivo X  \n### 1 - Contexto\nfoo"), "Objetivo X")
        self.assertEqual(objective_section("**Informações principais:** Na mesma linha\n1) Contexto\nfoo"), "Na mesma linha")

    def test_falls_back_without_both_headings(self):
        from explanation import objective_section
        self.assertIsNone(objective_section("Informações principais\nsem o título de contexto"))
        self.assertIsNone(objective_section("Sem seções. 1. Contexto"))
        self.assertIsNone(objective_section("Informações principais\n\n1. Contexto"))
        self.assertEqual(objective_of(STORIES["credito_completo"])["kind"], "interpretado")

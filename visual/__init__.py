"""Análise visual local de telas (sem rede): OCR + detecção de componentes + preparo para revisão.

O resultado é uma SUGESTÃO. Nada daqui pesa no cálculo BCP sem a confirmação do usuário
(ver visual.merge.apply_review).
"""

import logging
import time

ELEMENT_TYPES = {
    "input": "Campo",
    "button": "Botão",
    "checkbox": "Caixa de seleção",
    "table": "Tabela",
    "list": "Lista",
    "card": "Card",
    "modal": "Modal",
    "message": "Mensagem",
    "link": "Link",
    "other": "Outro",
}
SCREEN_KINDS = {"nova": "Tela nova", "alteracao": "Alteração em tela existente", "contexto": "Apenas contexto"}
SLOW_SECONDS = 10

logger = logging.getLogger(__name__)
_available = None


def available():
    """As dependências da análise visual local estão instaladas?"""
    global _available
    if _available is None:
        try:
            import cv2  # noqa: F401
            import numpy  # noqa: F401
            import onnxruntime  # noqa: F401
            import PIL  # noqa: F401
            import rapidocr  # noqa: F401
            _available = True
        except (ImportError, OSError):  # OSError: biblioteca de sistema ausente (ex.: no Docker)
            logger.warning("Análise visual local indisponível: dependências não instaladas ou incompletas.")
            _available = False
    return _available


def analyze(images, story=""):
    """Analisa as imagens já validadas por uploads.validate_images.

    Retorna {"screens": [...], "limitations": [...]}. Uma imagem com problema vira limitação
    da própria tela; as demais continuam.
    """
    from . import components, merge, ocr, preprocess

    screens = []
    for image in images:
        started = time.perf_counter()
        screen = {"index": image["index"], "status": "analisada", "texts": [], "elements": [], "hints": [], "limitations": []}
        try:
            bgr, info = preprocess.load(image["data"])
            texts = ocr.read(bgr)
            screen["texts"] = [{"text": t["text"], "score": round(t["score"], 2)} for t in texts]
            screen["elements"], screen["hints"] = components.detect(bgr, texts)
            screen["limitations"].extend(_limitations(info, texts, screen["elements"]))
        except preprocess.PreprocessError as error:
            screen.update(status="nao_analisada", limitations=[str(error)])
        except ocr.OcrUnavailable as error:
            screen.update(status="nao_analisada", limitations=[str(error)])
        except Exception as error:  # noqa: BLE001 — uma tela com problema não derruba as demais
            logger.warning("Falha inesperada na análise local da tela %d: %s", image["index"], type(error).__name__)
            screen.update(status="nao_analisada", elements=[], hints=[],
                          limitations=["Ocorreu um erro inesperado ao analisar esta imagem. Adicione os elementos manualmente."])
        elapsed = time.perf_counter() - started
        if elapsed > SLOW_SECONDS:
            screen["limitations"].append(f"A análise desta tela levou {elapsed:.0f} s.")
        # Só métricas no log: nada de textos, rótulos ou nomes de arquivo.
        logger.info("Tela %d analisada localmente em %.2f s (%d textos, %d elementos)",
                    image["index"], elapsed, len(screen["texts"]), len(screen["elements"]))
        screens.append(screen)

    merge.annotate(screens, story)
    return {"screens": screens, "limitations": GENERAL_LIMITATIONS}


GENERAL_LIMITATIONS = [
    "A análise local sugere elementos a partir do desenho e do texto das telas; revise antes de calcular.",
    "Componentes sem borda, ícones, temas escuros e telas muito densas costumam ser detectados com erro.",
    "Comportamentos dinâmicos, regras de negócio e integrações não são deduzidos das imagens.",
]


def _limitations(info, texts, elements):
    items = []
    if info["reduced"]:
        items.append(f"Imagem reduzida de {info['original'][0]}×{info['original'][1]} para {info['size'][0]}×{info['size'][1]} px; textos muito pequenos podem não ser lidos.")
    if min(info["original"]) < 300:
        items.append("Imagem pequena: a leitura de textos e componentes pode ficar imprecisa.")
    if not texts:
        items.append("Nenhum texto foi reconhecido nesta tela.")
    else:
        low = [t for t in texts if t["score"] < 0.8]
        if len(low) > len(texts) / 3:
            items.append("Parte dos textos foi lida com baixa confiança.")
    if not elements:
        items.append("Nenhum componente foi identificado automaticamente; adicione os elementos manualmente, se houver.")
    return items

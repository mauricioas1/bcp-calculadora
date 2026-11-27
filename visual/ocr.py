"""OCR local com RapidOCR usando SOMENTE os modelos empacotados (sem download, sem rede)."""

import threading
from pathlib import Path

_engine = None
_lock = threading.Lock()


class OcrUnavailable(Exception):
    pass


def _model_paths():
    import rapidocr

    models = Path(rapidocr.__file__).parent / "models"
    paths = {
        "Det.model_path": models / "PP-OCRv6_det_small.onnx",
        "Cls.model_path": models / "ch_ppocr_mobile_v2.0_cls_mobile.onnx",
        "Rec.model_path": models / "PP-OCRv6_rec_small.onnx",
    }
    missing = [path.name for path in paths.values() if not path.is_file()]
    if missing:
        raise OcrUnavailable("Modelos de OCR não encontrados na instalação; a leitura de textos está indisponível.")
    return {key: str(path) for key, path in paths.items()}


def _block_downloads():
    """Garantia extra: se o RapidOCR tentar baixar algo, falha em vez de acessar a rede."""
    from rapidocr.utils import download_file

    def refuse(*_args, **_kwargs):
        raise OcrUnavailable("O OCR tentou baixar arquivos da internet; isso é bloqueado no modo local.")

    download_file.DownloadFile.run = classmethod(refuse)


def get_engine():
    global _engine
    with _lock:
        if _engine is None:
            from rapidocr import RapidOCR

            _block_downloads()
            try:
                _engine = RapidOCR(params={**_model_paths(), "Global.log_level": "warning"})
            except OcrUnavailable:
                raise
            except Exception as error:  # falha ao carregar o runtime/modelos: vira limitação, não erro 500
                raise OcrUnavailable("Não foi possível iniciar a leitura de textos (OCR) neste servidor.") from error
        return _engine


def read(bgr):
    """Matriz BGR → [{text, score, box: [x, y, w, h]}] em ordem de leitura."""
    engine = get_engine()
    with _lock:  # a sessão ONNX é compartilhada entre requisições
        result = engine(bgr)
    texts = []
    if result is None or result.boxes is None:
        return texts
    for box, text, score in zip(result.boxes, result.txts, result.scores):
        text = (text or "").strip()
        if not text:
            continue
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        texts.append({
            "text": text,
            "score": float(score),
            "box": [int(min(xs)), int(min(ys)), int(max(xs) - min(xs)), int(max(ys) - min(ys))],
        })
    texts.sort(key=lambda t: (t["box"][1] // 10, t["box"][0]))
    return texts

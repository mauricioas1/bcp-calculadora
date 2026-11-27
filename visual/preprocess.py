"""Decodificação segura das imagens com Pillow (em memória, sem arquivos temporários)."""

import io
import warnings

import numpy as np
from PIL import Image, ImageOps

MAX_PIXELS = 40_000_000  # proteção contra "bombas de descompressão"
MAX_SIDE = 1600

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class PreprocessError(Exception):
    pass


def load(data):
    """bytes → (matriz BGR uint8 com lado maior ≤ MAX_SIDE, info)."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                width, height = image.size  # lido do cabeçalho, antes de decodificar
                if width * height > MAX_PIXELS:
                    raise PreprocessError("Imagem grande demais para analisar (limite de 40 megapixels).")
                image.load()
                image = ImageOps.exif_transpose(image)
                if image.mode in ("RGBA", "LA", "P"):
                    rgba = image.convert("RGBA")
                    background = Image.new("RGB", rgba.size, "white")
                    background.paste(rgba, mask=rgba.getchannel("A"))
                    image = background
                else:
                    image = image.convert("RGB")
                original = image.size
                image.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
                rgb = np.asarray(image, dtype=np.uint8)
    except PreprocessError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise PreprocessError("Imagem grande demais para analisar (limite de 40 megapixels).") from None
    except (OSError, ValueError, SyntaxError):
        raise PreprocessError("Não foi possível ler a imagem: o arquivo parece corrompido.") from None
    bgr = np.ascontiguousarray(rgb[:, :, ::-1])
    size = (bgr.shape[1], bgr.shape[0])
    return bgr, {"original": original, "size": size, "reduced": size != original}

"""Validação das imagens anexadas à história (sem bibliotecas externas).

O formato é detectado pela assinatura binária (magic bytes), nunca pela extensão ou pelo
MIME informado pelo navegador. As imagens ficam só em memória durante a requisição: nada é
gravado em disco nem devolvido ao navegador.
"""

import os
import re

MAX_IMAGES = 6
GEMINI_INLINE_BYTES = 19 * 1024 * 1024
ACCEPTED = {"image/png": "PNG", "image/jpeg": "JPG", "image/webp": "WEBP"}


def _env_mb(name, default):
    try:
        value = float(os.getenv(name, default))
    except ValueError:
        value = float(default)
    return max(value, 0.1)


def limits():
    """Limites atuais (lidos do ambiente a cada chamada, para serem configuráveis)."""
    image_mb = _env_mb("BCP_MAX_IMAGE_MB", 5)
    request_mb = _env_mb("BCP_MAX_REQUEST_MB", 20)
    return {
        "max_images": MAX_IMAGES,
        "max_image_mb": image_mb,
        "max_image_bytes": int(image_mb * 1024 * 1024),
        "max_request_mb": request_mb,
        "max_request_bytes": int(request_mb * 1024 * 1024),
        "accepted": list(ACCEPTED),
    }


def detect_mime(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def safe_filename(name):
    """Só o nome base, sem caminho e sem caracteres de controle, para exibição."""
    base = re.split(r"[\\/]", name or "")[-1]
    base = re.sub(r"[\x00-\x1f\x7f]", "", base).strip()
    return (base or "imagem")[:120]


def _format_mb(value):
    return f"{value:g}".replace(".", ",")


def validate_images(files):
    """Valida uma lista de FileStorage.

    Retorna (images, errors). `images` = [{index, filename, mime, data, size}].
    Qualquer erro invalida a requisição inteira: nenhuma imagem é descartada em silêncio.
    """
    current = limits()
    files = [storage for storage in files if storage is not None and (storage.filename or storage.content_length)]
    if len(files) > current["max_images"]:
        return [], [{"name": "", "reason": f"Envie no máximo {current['max_images']} imagens por história."}]

    images, errors = [], []
    for position, storage in enumerate(files, start=1):
        name = safe_filename(storage.filename)
        data = storage.read(current["max_image_bytes"] + 1)
        if not data:
            errors.append({"name": name, "reason": "arquivo vazio."})
            continue
        if len(data) > current["max_image_bytes"]:
            errors.append({"name": name, "reason": f"acima do limite de {_format_mb(current['max_image_mb'])} MB."})
            continue
        mime = detect_mime(data)
        if mime is None:
            errors.append({"name": name, "reason": "formato não aceito. Use PNG, JPG ou WEBP."})
            continue
        images.append({"index": position, "filename": name, "mime": mime, "data": data, "size": len(data)})

    if errors:
        return [], errors
    # O Gemini limita a requisição inline (texto + imagens em base64) a 20 MB; reservamos 1 MB para o texto.
    if sum(image["size"] for image in images) * 4 / 3 > GEMINI_INLINE_BYTES:
        return [], [{"name": "", "reason": "o conjunto de imagens é grande demais para a análise. Use menos imagens ou imagens menores."}]
    return images, []

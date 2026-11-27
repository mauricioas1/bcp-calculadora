"""Telas sintéticas geradas com Pillow para testar a análise visual local (sem arquivos no repositório).

Usa a fonte embutida do Pillow (load_default com tamanho), que existe no Windows e no Docker.
"""
import io

from PIL import Image, ImageDraw, ImageFont


def _font(size):
    return ImageFont.load_default(size=size)


def _png(image):
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def form_screen():
    """Formulário: 3 campos com borda (2 obrigatórios), botão preenchido e menção ao Serasa."""
    image = Image.new("RGB", (1000, 520), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 20), "Cadastro de proposta", font=_font(28), fill="#222")
    for i, (label, required) in enumerate([("CPF", True), ("Nome completo", True), ("Valor solicitado", False)]):
        y = 110 + i * 90
        draw.text((40, y - 28), label + (" *" if required else ""), font=_font(18), fill="#222")
        draw.rectangle([40, y, 460, y + 38], outline="#9aa0a6", width=1)
    draw.rounded_rectangle([40, 400, 240, 440], 4, fill="#1d634c")
    draw.text((62, 410), "Enviar proposta", font=_font(18), fill="white")
    draw.text((540, 110), "Consultar Serasa antes do envio", font=_font(18), fill="#222")
    return _png(image)


def table_screen():
    """Tabela 4 colunas × 4 linhas com grade."""
    image = Image.new("RGB", (1000, 400), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 20), "Propostas", font=_font(28), fill="#222")
    x, y, colw, rowh, cols, rows = 40, 80, 220, 40, 4, 4
    draw.rectangle([x, y, x + cols * colw, y + rowh], fill="#eef2ef")
    for r in range(rows + 2):
        draw.line([x, y + r * rowh, x + cols * colw, y + r * rowh], fill="#b8c0ba", width=1)
    for c in range(cols + 1):
        draw.line([x + c * colw, y, x + c * colw, y + (rows + 1) * rowh], fill="#b8c0ba", width=1)
    for c, head in enumerate(["Proposta", "Cliente", "Valor", "Status"]):
        draw.text((x + c * colw + 10, y + 10), head, font=_font(16), fill="#222")
    for r in range(rows):
        for c in range(cols):
            draw.text((x + c * colw + 10, y + (r + 1) * rowh + 10), f"Item {r + 1}{c + 1}", font=_font(16), fill="#222")
    return _png(image)


def panel_screen():
    """Painel com borda e uma divisória horizontal + título com letras fechadas (B, P): não é tabela nem checkbox."""
    image = Image.new("RGB", (1000, 420), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 20), "BOAS PRÁTICAS DO BPO", font=_font(40), fill="#222")
    draw.rectangle([40, 100, 900, 380], outline="#c8cfc9", width=1)
    draw.line([60, 170, 880, 170], fill="#c8cfc9", width=1)
    draw.text((60, 120), "Resumo do período", font=_font(20), fill="#222")
    draw.text((60, 190), "Texto informativo sem componentes de formulário.", font=_font(16), fill="#444")
    return _png(image)


FORM_WORDS = ["Cadastro", "proposta", "CPF", "Nome", "completo", "Valor", "solicitado", "Enviar", "Consultar", "Serasa", "envio"]


def image_entry(index, data, name="tela.png"):
    return {"index": index, "filename": name, "mime": "image/png", "data": data, "size": len(data)}

"""Detecção heurística de componentes de interface com OpenCV + textos do OCR.

Validada na prova de conceito (SPECS/analise-visual-local/POC.md): boa em wireframes e formulários
simples, fraca em interfaces ricas. Por isso cada elemento sai com uma confiança e tudo passa pela
revisão do usuário.
"""

import re
import unicodedata

import cv2
import numpy as np

BUTTON_WORDS = {
    "salvar", "enviar", "confirmar", "cancelar", "voltar", "continuar", "avancar", "proximo", "buscar", "pesquisar",
    "filtrar", "limpar", "adicionar", "novo", "nova", "excluir", "remover", "editar", "aprovar", "reprovar",
    "entrar", "sair", "concluir", "finalizar", "pagar", "comprar", "exportar", "importar", "baixar", "ok", "fechar",
}
MESSAGE_PATTERNS = [r"\berro\b", r"\bsucesso\b", r"\batencao\b", r"\binvalid", r"\bobrigatori", r"\bnao foi possivel\b", r"\bfalha\b"]
NOT_A_LABEL = re.compile(r"^[\d\s%.,/:-]+$|^\d+\s*(de|/)\s*\d+$")


def _norm(text):
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def iou(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x1, y1, x2, y2 = max(ax, bx), max(ay, by), min(ax + aw, bx + bw), min(ay + ah, by + bh)
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    union = aw * ah + bw * bh - inter
    return inter / union if union else 0


def inside(a, b, tol=4):
    return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[0] + a[2] <= b[0] + b[2] + tol and a[1] + a[3] <= b[1] + b[3] + tol


def _runs(mask):
    runs, previous = 0, False
    for value in mask:
        if value and not previous:
            runs += 1
        previous = bool(value)
    return runs


def detect_tables(gray):
    """Tabelas com grade: linhas que atravessam quase toda a região. Retorna (tabelas, máscara de linhas horizontais)."""
    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 15, 5)
    h_lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (60, 1)))
    v_lines = cv2.morphologyEx(binary, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40)))
    grid = cv2.dilate(cv2.bitwise_or(h_lines, v_lines), np.ones((3, 3), np.uint8))
    tables = []
    contours, _ = cv2.findContours(grid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < 200 or h < 80:
            continue
        rows = _runs((h_lines[y:y + h, x:x + w] > 0).sum(axis=1) > 0.85 * w)
        cols = _runs((v_lines[y:y + h, x:x + w] > 0).sum(axis=0) > 0.85 * h)
        if rows >= 4 and cols >= 3:
            tables.append({"type": "table", "box": [x, y, w, h], "rows": rows - 2, "cols": cols - 1})
    return tables, h_lines


def detect_rects(gray):
    edges = cv2.dilate(cv2.Canny(gray, 30, 90), np.ones((2, 2), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    rects = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if w < 12 or h < 12:
            continue
        fill = cv2.contourArea(contour) / float(w * h)
        corners = len(cv2.approxPolyDP(contour, 0.04 * cv2.arcLength(contour, True), True))
        if fill < 0.80 and not (corners == 4 and fill >= 0.65):
            continue
        rects.append([x, y, w, h])
    rects.sort(key=lambda r: -r[2] * r[3])
    kept = []
    for rect in rects:
        if all(iou(rect, other) < 0.75 for other in kept):
            kept.append(rect)
    return kept


def _centered(texts, box):
    left = min(t["box"][0] for t in texts) - box[0]
    right = box[0] + box[2] - max(t["box"][0] + t["box"][2] for t in texts)
    return abs(left - right) < 0.25 * box[2]


def _is_button_word(text):
    words = re.findall(r"[a-z]+", _norm(text))
    return 0 < len(words) <= 3 and words[0] in BUTTON_WORDS


def detect(bgr, texts):
    """Retorna (elementos, indícios da tela). Elementos: {type, label, origin, confidence, hints, box}."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    tables, h_lines = detect_tables(gray)
    page_mean = float(gray.mean())
    found = [{"type": "table", "box": t["box"], "label": f"{t['rows']} linhas × {t['cols']} colunas (aprox.)",
              "origin": "geometria", "confidence": "alta" if _texts_in(texts, t["box"]) >= 4 else "media"} for t in tables]
    containers = []

    for x, y, w, h in detect_rects(gray):
        box = [x, y, w, h]
        if any(inside(box, t["box"]) for t in tables):
            continue
        roi = gray[y + 3:y + h - 3, x + 3:x + w - 3]
        if roi.size == 0:
            continue
        mean, std = float(roi.mean()), float(roi.std())
        filled = mean < 170 or float(hsv[y + 3:y + h - 3, x + 3:x + w - 3, 1].mean()) > 60
        inner = [t for t in texts if inside(t["box"], [x - 2, y - 2, w + 4, h + 4])]
        inner_text = " ".join(t["text"] for t in inner)
        words = len(inner_text.split())
        ratio = w / h
        if inner_text and NOT_A_LABEL.match(inner_text.strip()):
            continue  # contadores ("3 de 6"), percentuais, números
        if 12 <= w <= 40 and 0.75 <= ratio <= 1.33 and not filled:
            if std > 60 or any(iou(box, t["box"]) > 0 and not inside(t["box"], box) for t in texts):
                continue  # letras fechadas (B, P, O) e ícones
            label = _text_right_of(texts, box)
            found.append({"type": "checkbox", "box": box, "label": label, "origin": "geometria",
                          "confidence": "media" if label else "baixa"})
        elif 24 <= h <= 80 and 1.2 <= ratio <= 9 and filled and 0 < words <= 4:
            found.append({"type": "button", "box": box, "label": inner_text, "origin": "geometria+texto", "confidence": "alta"})
        elif 24 <= h <= 80 and 1.2 <= ratio <= 7 and not filled and 0 < words <= 3 and w < 320 and _centered(inner, box):
            confidence = "media" if _is_button_word(inner_text) else "baixa"
            found.append({"type": "button", "box": box, "label": inner_text, "origin": "geometria+texto", "confidence": confidence})
        elif 24 <= h <= 70 and ratio >= 3 and not filled:
            if inner and _centered(inner, box) and w < 260:
                continue  # etiquetas/chips com texto centralizado
            found.append({"type": "input", "box": box, "label": "", "origin": "geometria", "placeholder": inner_text})
        elif h > 60 and w > 200:
            containers.append({"box": box})

    found.extend(_lists_and_cards(containers))
    found.extend(_modals(containers, gray, page_mean))
    found.extend(_line_inputs(h_lines, found, texts))
    _attach_labels(found, texts)
    found.extend(_text_only_elements(found, texts))
    hints = _screen_hints(texts)
    for element in found:
        element.setdefault("hints", [])
    return found, hints


def _texts_in(texts, box):
    return sum(1 for t in texts if inside(t["box"], box))


def _text_right_of(texts, box):
    x, y, w, h = box
    near = [t for t in texts if 0 <= t["box"][0] - (x + w) < 40 and abs((t["box"][1] + t["box"][3] / 2) - (y + h / 2)) < h]
    return near[0]["text"] if near else ""


def _lists_and_cards(containers):
    found, groups = [], []
    for container in sorted(containers, key=lambda c: c["box"][1]):
        for group in groups:
            last = group[-1]["box"]
            box = container["box"]
            if abs(box[0] - last[0]) < 8 and abs(box[3] - last[3]) < 10 and 0 <= box[1] - (last[1] + last[3]) < 40:
                group.append(container)
                break
        else:
            groups.append([container])
    for group in groups:
        if len(group) >= 3:
            x0, y0 = group[0]["box"][:2]
            x1 = max(c["box"][0] + c["box"][2] for c in group)
            y1 = group[-1]["box"][1] + group[-1]["box"][3]
            found.append({"type": "list", "box": [x0, y0, x1 - x0, y1 - y0], "label": f"{len(group)} itens",
                          "origin": "geometria", "confidence": "media"})
            container_used = {id(c) for c in group}
            for c in group:
                c["used"] = id(c) in container_used
    return found


def _modals(containers, gray, page_mean):
    found = []
    for container in containers:
        if container.get("used"):
            continue
        x, y, w, h = container["box"]
        if w * h > 0.15 * gray.size and page_mean < 200 and float(gray[y:y + h, x:x + w].mean()) > page_mean + 40:
            found.append({"type": "modal", "box": container["box"], "label": "", "origin": "geometria", "confidence": "media"})
    return found


def _line_inputs(h_lines, found, texts):
    """Campos só com linha inferior (estilo Material): linha isolada com texto logo acima."""
    result = []
    contours, _ = cv2.findContours(h_lines, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if not (150 <= w <= 1000 and h <= 4):
            continue
        box = [x, y - 38, w, 38 + h]
        if any(iou(box, f["box"]) > 0.2 or inside([x, y, w, h], f["box"], 6) for f in found + result):
            continue
        if any(0 < y - (t["box"][1] + t["box"][3]) < 70 and abs(t["box"][0] - x) < 20 for t in texts):
            result.append({"type": "input", "box": box, "label": "", "origin": "geometria", "placeholder": "", "line": True})
    return result


def _attach_labels(found, texts):
    for element in found:
        if element["type"] != "input":
            continue
        x, y, w, h = element["box"]
        above = [t for t in texts if t["box"][1] + t["box"][3] <= y + 4 and y - t["box"][1] < 45 and abs(t["box"][0] - x) < 40]
        left = [t for t in texts if t["box"][0] + t["box"][2] <= x and x - (t["box"][0] + t["box"][2]) < 30
                and abs((t["box"][1] + t["box"][3] / 2) - (y + h / 2)) < h / 2]
        candidates = [t for t in (above[-1:] + left[-1:]) if not NOT_A_LABEL.match(t["text"])]
        if candidates:
            raw = candidates[0]["text"]
            element["label"] = raw.replace("*", "").strip(" :")
            element["origin"] = "geometria+texto"
            if "*" in raw:
                element["hints"] = ["Possível campo obrigatório (asterisco no rótulo)."]
        elif element.get("placeholder"):
            element["label"] = element["placeholder"]
        element["confidence"] = "alta" if element["label"] and not element.get("line") else ("media" if element["label"] else "baixa")
        element.pop("placeholder", None)
        element.pop("line", None)


def _text_only_elements(found, texts):
    """Sugestões baseadas só no texto: botões sem borda (palavras de ação) e mensagens."""
    result = []
    covered = [f["box"] for f in found]
    for t in texts:
        if any(inside(t["box"], box) for box in covered):
            continue
        normalized = _norm(t["text"])
        if _is_button_word(t["text"]) and len(t["text"]) <= 25:
            result.append({"type": "button", "box": t["box"], "label": t["text"], "origin": "texto", "confidence": "baixa"})
        elif any(re.search(pattern, normalized) for pattern in MESSAGE_PATTERNS) and len(t["text"]) > 8:
            result.append({"type": "message", "box": t["box"], "label": t["text"][:80], "origin": "texto", "confidence": "media"})
    return result


def _screen_hints(texts):
    """Indícios que NÃO entram no cálculo: menções a sistemas externos lidas na tela."""
    from local_classifier import NAMED_SYSTEMS

    text = " ".join(_norm(t["text"]) for t in texts)
    systems = [name for name, patterns in NAMED_SYSTEMS.items() if any(re.search(p, text) for p in patterns)]
    return [f"Menção a sistema externo na tela: {name} (indício para validação; não entra no cálculo)." for name in systems]

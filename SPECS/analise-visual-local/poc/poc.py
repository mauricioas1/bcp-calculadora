"""Prova de conceito: detecção local de componentes de UI (OpenCV) + OCR (RapidOCR).

Gera telas sintéticas com gabarito, roda a detecção e mede precisão/recall por tipo.
Uso: poc-venv/Scripts/python poc/poc.py <pasta_saida> [imagem_real ...]
"""
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = "C:/Windows/Fonts/segoeui.ttf"
FONT_BOLD = "C:/Windows/Fonts/segoeuib.ttf"


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT, size)


# ---------------------------------------------------------------------------
# Telas sintéticas com gabarito
# ---------------------------------------------------------------------------

class Screen:
    def __init__(self, w=1280, h=800, bg="white"):
        self.img = Image.new("RGB", (w, h), bg)
        self.d = ImageDraw.Draw(self.img)
        self.truth = []
        self.texts = []

    def text(self, xy, s, size=16, bold=False, fill="#222"):
        self.d.text(xy, s, font=font(size, bold), fill=fill)
        self.texts.append(s)

    def title(self, s, y=30):
        self.text((40, y), s, 28, True)

    def input(self, x, y, w, label, required=False, placeholder="", style="box", h=38):
        self.text((x, y - 26), label + (" *" if required else ""), 15)
        if style == "box":
            self.d.rectangle([x, y, x + w, y + h], outline="#9aa0a6", width=1, fill="white")
        else:  # material: só linha inferior
            self.d.line([x, y + h, x + w, y + h], fill="#9aa0a6", width=2)
        if placeholder:
            self.text((x + 10, y + 9), placeholder, 14, fill="#9aa0a6")
        self.truth.append({"type": "input", "box": [x, y, w, h], "label": label, "required": required})

    def button(self, x, y, label, kind="primary", w=None, h=40):
        w = w or 40 + len(label) * 10
        if kind == "primary":
            self.d.rounded_rectangle([x, y, x + w, y + h], 4, fill="#1d634c")
            self.d.text((x + 20, y + 9), label, font=font(15, True), fill="white")
        elif kind == "outline":
            self.d.rounded_rectangle([x, y, x + w, y + h], 4, outline="#1d634c", width=2, fill="white")
            self.d.text((x + 20, y + 9), label, font=font(15, True), fill="#1d634c")
        else:  # texto puro (sem borda)
            self.d.text((x + 20, y + 9), label, font=font(15, True), fill="#1d634c")
        self.texts.append(label)
        self.truth.append({"type": "button", "box": [x, y, w, h], "label": label})

    def checkbox(self, x, y, label, checked=False):
        self.d.rectangle([x, y, x + 18, y + 18], outline="#555", width=2, fill="white")
        if checked:
            self.d.line([x + 4, y + 9, x + 8, y + 14, x + 15, y + 4], fill="#1d634c", width=3)
        self.text((x + 28, y - 2), label, 15)
        self.truth.append({"type": "checkbox", "box": [x, y, 18, 18], "label": label})

    def table(self, x, y, cols, rows, colw=200, rowh=36):
        w, h = cols * colw, (rows + 1) * rowh
        self.d.rectangle([x, y, x + w, y + rowh], fill="#eef2ef")
        for r in range(rows + 2):
            self.d.line([x, y + r * rowh, x + w, y + r * rowh], fill="#c8cfc9", width=1)
        for c in range(cols + 1):
            self.d.line([x + c * colw, y, x + c * colw, y + h], fill="#c8cfc9", width=1)
        headers = ["Proposta", "Cliente", "Valor", "Status", "Data", "Ações"][:cols]
        for c, head in enumerate(headers):
            self.text((x + c * colw + 10, y + 8), head, 14, True)
        for r in range(rows):
            for c in range(cols):
                self.text((x + c * colw + 10, y + (r + 1) * rowh + 8), f"Item {r + 1}.{c + 1}", 14)
        self.truth.append({"type": "table", "box": [x, y, w, h], "rows": rows, "cols": cols})


def build_screens():
    screens = {}

    s = Screen()
    s.title("Cadastro de proposta")
    s.input(40, 130, 420, "CPF", True, "000.000.000-00")
    s.input(500, 130, 420, "Nome completo", True)
    s.input(40, 220, 420, "Valor solicitado", False, "R$ 0,00")
    s.input(500, 220, 420, "E-mail")
    s.checkbox(40, 300, "Aceito os termos de uso")
    s.button(40, 360, "Enviar proposta")
    s.button(240, 360, "Cancelar", "outline")
    screens["s1_formulario"] = s

    s = Screen()
    s.title("Propostas")
    s.input(40, 120, 500, "Pesquisar", False, "Digite o CPF")
    s.button(560, 120, "Buscar")
    s.table(40, 200, 5, 5, colw=220)
    screens["s2_tabela"] = s

    s = Screen()
    s.title("Minhas solicitações")
    for i in range(4):
        y = 110 + i * 90
        s.d.rounded_rectangle([40, y, 900, y + 72], 6, outline="#dce2d9", width=1, fill="#fafbf9")
        s.text((60, y + 12), f"Solicitação #{1020 + i}", 17, True)
        s.text((60, y + 40), "Aguardando análise do gerente", 14, fill="#666")
        s.truth.append({"type": "card", "box": [40, y, 860, 72]})
    s.truth.append({"type": "list", "box": [40, 110, 860, 342]})
    s.button(960, 110, "Nova solicitação")
    screens["s3_lista"] = s

    s = Screen(bg="#7d837f")
    s.d.rectangle([340, 150, 940, 560], fill="white")
    s.truth.append({"type": "modal", "box": [340, 150, 600, 410]})
    s.text((370, 175), "Reprovar proposta", 22, True)
    s.input(370, 260, 540, "Motivo", True)
    s.input(370, 350, 540, "Observação")
    s.button(370, 470, "Confirmar")
    s.button(530, 470, "Voltar", "outline")
    screens["s4_modal"] = s

    s = Screen()
    s.title("Endereço (estilo material)")
    s.input(40, 140, 420, "CEP", True, style="line")
    s.input(500, 140, 420, "Logradouro", style="line")
    s.input(40, 240, 420, "Cidade", style="line")
    s.button(40, 320, "SALVAR", "text")
    s.button(200, 320, "Continuar")
    screens["s5_material"] = s

    return screens


# ---------------------------------------------------------------------------
# Detecção
# ---------------------------------------------------------------------------

def iou(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    x1, y1, x2, y2 = max(ax, bx), max(ay, by), min(ax + aw, bx + bw), min(ay + ah, by + bh)
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    union = aw * ah + bw * bh - inter
    return inter / union if union else 0


def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def detect_tables(gray):
    bw = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 15, 5)
    h_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (60, 1)))
    v_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40)))
    grid = cv2.bitwise_or(h_lines, v_lines)
    tables = []
    contours, _ = cv2.findContours(cv2.dilate(grid, np.ones((3, 3))), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w < 200 or h < 80:
            continue
        # Só contam linhas que atravessam quase toda a região (grade), não bordas de campos internos.
        hs = (h_lines[y:y + h, x:x + w] > 0).sum(axis=1) > 0.85 * w
        vs = (v_lines[y:y + h, x:x + w] > 0).sum(axis=0) > 0.85 * h
        n_row_lines, n_col_lines = count_runs(hs), count_runs(vs)
        if n_row_lines >= 4 and n_col_lines >= 3:
            tables.append({"type": "table", "box": [x, y, w, h], "rows": n_row_lines - 2, "cols": n_col_lines - 1})
    return tables, h_lines


def count_runs(profile):
    runs, inside = 0, False
    for value in profile:
        if value and not inside:
            runs += 1
        inside = bool(value)
    return runs


def detect_rects(img, gray):
    edges = cv2.Canny(gray, 30, 90)
    edges = cv2.dilate(edges, np.ones((2, 2)))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    rects = []
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w < 12 or h < 12:
            continue
        ratio = cv2.contourArea(c) / float(w * h)
        corners = len(cv2.approxPolyDP(c, 0.04 * cv2.arcLength(c, True), True))
        if ratio < 0.80 and not (corners == 4 and ratio >= 0.65):
            continue
        rects.append([x, y, w, h])
    # remove duplicatas (bordas interna/externa do mesmo retângulo)
    rects.sort(key=lambda r: -r[2] * r[3])
    kept = []
    for r in rects:
        if all(iou(r, k) < 0.75 for k in kept):
            kept.append(r)
    return kept


def classify(img, gray, rects, ocr, tables, h_lines=None):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    page_mean = float(gray.mean())
    found = list(tables)
    for x, y, w, h in rects:
        if any(inside([x, y, w, h], t["box"]) for t in tables):
            continue
        roi = gray[y + 3:y + h - 3, x + 3:x + w - 3]
        if roi.size == 0:
            continue
        mean, std = float(roi.mean()), float(roi.std())
        sat = float(hsv[y + 3:y + h - 3, x + 3:x + w - 3, 1].mean())
        filled = mean < 170 or sat > 60
        texts = [t for t in ocr if inside(t["box"], [x - 2, y - 2, w + 4, h + 4])]
        words = sum(len(t["text"].split()) for t in texts)
        ratio = w / h
        overlaps_text = any(iou([x, y, w, h], t["box"]) > 0 and not inside(t["box"], [x, y, w, h]) for t in ocr)
        if 12 <= w <= 40 and 0.75 <= ratio <= 1.33 and not filled:
            if overlaps_text or std > 60:
                continue  # letras fechadas (B, P, O) e ícones
            kind = "checkbox"
        elif 24 <= h <= 80 and 1.2 <= ratio <= 9 and filled and 0 < words <= 4:
            kind = "button"
        elif 24 <= h <= 80 and 1.2 <= ratio <= 7 and not filled and 0 < words <= 3 and w < 320 and texts and centered(texts, [x, y, w, h]):
            kind = "button"
        elif 24 <= h <= 70 and ratio >= 3 and not filled:
            kind = "input"
        elif h > 60 and w > 200:
            kind = "container"
        else:
            continue
        found.append({"type": kind, "box": [x, y, w, h], "text": " ".join(t["text"] for t in texts)})

    # listas: >= 3 contêineres de altura parecida, alinhados à esquerda, empilhados
    containers = sorted([f for f in found if f["type"] == "container"], key=lambda f: f["box"][1])
    groups = []
    for c in containers:
        for g in groups:
            last = g[-1]["box"]
            if abs(c["box"][0] - last[0]) < 8 and abs(c["box"][3] - last[3]) < 10 and 0 <= c["box"][1] - (last[1] + last[3]) < 40:
                g.append(c)
                break
        else:
            groups.append([c])
    for g in groups:
        if len(g) >= 3:
            for c in g:
                c["type"] = "card"
            x0, y0 = g[0]["box"][:2]
            x1 = max(c["box"][0] + c["box"][2] for c in g)
            y1 = g[-1]["box"][1] + g[-1]["box"][3]
            found.append({"type": "list", "box": [x0, y0, x1 - x0, y1 - y0]})

    # modal: contêiner grande com fundo escurecido ao redor
    for c in [f for f in found if f["type"] == "container"]:
        x, y, w, h = c["box"]
        if w * h > 0.15 * gray.size and page_mean < 200 and float(gray[y:y + h, x:x + w].mean()) > page_mean + 40:
            c["type"] = "modal"

    # campos só com linha inferior (estilo Material): linha horizontal isolada com texto logo acima
    if h_lines is not None:
        contours, _ = cv2.findContours(h_lines, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in contours:
            x, y, w, h = cv2.boundingRect(c)
            if not (150 <= w <= 1000 and h <= 4):
                continue
            box = [x, y - 38, w, 38 + h]
            if any(iou(box, f["box"]) > 0.2 or inside([x, y, w, h], f["box"], 6) for f in found):
                continue
            above = [t for t in ocr if 0 < y - (t["box"][1] + t["box"][3]) < 70 and abs(t["box"][0] - x) < 20]
            if above:
                found.append({"type": "input", "box": box, "text": "", "style": "linha"})

    # rótulos de campos e indício de obrigatório (asterisco)
    for f in found:
        if f["type"] != "input":
            continue
        x, y, w, h = f["box"]
        near = [t for t in ocr if t["box"][1] + t["box"][3] <= y + 4 and y - t["box"][1] < 45 and abs(t["box"][0] - x) < 40]
        if near:
            label = near[-1]["text"]
            f["label"] = label.replace("*", "").strip()
            f["required_hint"] = "*" in label
    return found


def inside(a, b, tol=4):
    return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[0] + a[2] <= b[0] + b[2] + tol and a[1] + a[3] <= b[1] + b[3] + tol


def centered(texts, box):
    tx = min(t["box"][0] for t in texts)
    tr = max(t["box"][0] + t["box"][2] for t in texts)
    left, right = tx - box[0], box[0] + box[2] - tr
    return abs(left - right) < 0.25 * box[2]


def run_ocr(engine, path):
    result = engine(str(path))
    out = []
    if result.boxes is None:
        return out
    for box, text, score in zip(result.boxes, result.txts, result.scores):
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        out.append({"text": text, "score": float(score), "box": [int(min(xs)), int(min(ys)), int(max(xs) - min(xs)), int(max(ys) - min(ys))]})
    return out


def evaluate(truth, found, types):
    stats = {}
    for kind in types:
        t = [g for g in truth if g["type"] == kind]
        f = [d for d in found if d["type"] == kind]
        used, tp = set(), 0
        for g in t:
            for i, d in enumerate(f):
                if i not in used and iou(g["box"], d["box"]) >= 0.5:
                    used.add(i)
                    tp += 1
                    break
        stats[kind] = {"truth": len(t), "found": len(f), "tp": tp}
    return stats


def tokens(texts):
    return [w for s in texts for w in re.findall(r"[a-z0-9]+", norm(s)) if len(w) > 1]


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    from rapidocr import RapidOCR
    engine = RapidOCR()

    screens = build_screens()
    # variação: S1 reduzida e em JPEG de baixa qualidade
    small = screens["s1_formulario"].img.resize((960, 600))
    small.save(out / "s6_baixa_qualidade.jpg", quality=55)
    scale = 960 / 1280
    s6_truth = [{**g, "box": [int(v * scale) for v in g["box"]]} for g in screens["s1_formulario"].truth]

    cases = []
    for name, s in screens.items():
        path = out / f"{name}.png"
        s.img.save(path)
        cases.append((name, path, s.truth, s.texts))
    cases.append(("s6_baixa_qualidade", out / "s6_baixa_qualidade.jpg", s6_truth, screens["s1_formulario"].texts))

    types = ["input", "button", "checkbox", "table", "card", "list", "modal"]
    totals = {k: {"truth": 0, "found": 0, "tp": 0} for k in types}
    report = []
    for name, path, truth, texts in cases:
        img = cv2.imread(str(path))
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        t0 = time.perf_counter()
        ocr = run_ocr(engine, path)
        t1 = time.perf_counter()
        tables, h_lines = detect_tables(gray)
        found = classify(img, gray, detect_rects(img, gray), ocr, tables, h_lines)
        t2 = time.perf_counter()
        stats = evaluate(truth, found, types)
        for k, v in stats.items():
            for m in v:
                totals[k][m] += v[m]
        expected = tokens(texts)
        got = set(tokens([o["text"] for o in ocr]))
        word_recall = sum(1 for w in expected if w in got) / max(len(expected), 1)
        labels = {g["label"]: g.get("required") for g in truth if g["type"] == "input"}
        found_labels = {f.get("label", ""): f.get("required_hint") for f in found if f["type"] == "input"}
        label_hits = sum(1 for lab in labels if any(norm(lab) == norm(fl) for fl in found_labels))
        required_hits = sum(1 for lab, req in labels.items() if req and any(norm(lab) == norm(fl) and r for fl, r in found_labels.items()))
        report.append({
            "screen": name, "ocr_s": round(t1 - t0, 2), "cv_s": round(t2 - t1, 3), "word_recall": round(word_recall, 2),
            "labels": f"{label_hits}/{len(labels)}", "required": f"{required_hits}/{sum(1 for r in labels.values() if r)}",
            "stats": {k: v for k, v in stats.items() if v["truth"] or v["found"]},
            "found": [{k: v for k, v in f.items() if k != "box"} for f in found],
        })
        draw(img, found, out / f"{name}_deteccao.png")

    for real in sys.argv[2:]:
        path = Path(real)
        img = cv2.imread(str(path))
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        t0 = time.perf_counter()
        ocr = run_ocr(engine, path)
        t1 = time.perf_counter()
        tables, h_lines = detect_tables(gray)
        found = classify(img, gray, detect_rects(img, gray), ocr, tables, h_lines)
        t2 = time.perf_counter()
        counts = {}
        for f in found:
            counts[f["type"]] = counts.get(f["type"], 0) + 1
        report.append({"screen": "REAL " + path.name, "ocr_s": round(t1 - t0, 2), "cv_s": round(t2 - t1, 3), "counts": counts,
                       "ocr_sample": [o["text"] for o in ocr[:25]]})
        draw(img, found, out / f"real_{path.stem}_deteccao.png")

    precision_recall = {
        k: {**v, "precision": round(v["tp"] / v["found"], 2) if v["found"] else None,
            "recall": round(v["tp"] / v["truth"], 2) if v["truth"] else None}
        for k, v in totals.items()
    }
    (out / "report.json").write_text(json.dumps({"totals": precision_recall, "screens": report}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(precision_recall, ensure_ascii=False, indent=1))
    for r in report:
        print(r["screen"], {k: r[k] for k in r if k in ("ocr_s", "cv_s", "word_recall", "labels", "required", "counts")})


COLORS = {"input": (0, 160, 0), "button": (200, 80, 0), "checkbox": (180, 0, 180), "table": (0, 0, 220),
          "card": (0, 140, 200), "list": (0, 90, 255), "modal": (90, 0, 160), "container": (130, 130, 130)}


def draw(img, found, path):
    canvas = img.copy()
    for f in found:
        x, y, w, h = f["box"]
        color = COLORS.get(f["type"], (0, 0, 0))
        cv2.rectangle(canvas, (x, y), (x + w, y + h), color, 2)
        cv2.putText(canvas, f["type"], (x, max(12, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)
    cv2.imwrite(str(path), canvas)


if __name__ == "__main__":
    main()

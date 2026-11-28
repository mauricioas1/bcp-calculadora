import json
import os
from datetime import datetime, timezone
import urllib.error
import urllib.request

from flask import Flask, jsonify, render_template, request

import distribution
import multimodal
import story_files
import uploads
import visual
from explanation import build_analysis, build_objective
from local_classifier import analyze_locally
from visual import merge

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = uploads.limits()["max_request_bytes"]

AI_ERRORS = (ValueError, urllib.error.HTTPError, urllib.error.URLError, TimeoutError)
MODES = ("local", "inteligente")

SCORES = {
    "XS": 1,
    "S": 2,
    "M": 3,
    "L": 5,
    "XL": 8,
}

CATEGORIES = ("business_rules", "interface_elements", "boundaries")
MAX_STORY_CHARS = 70000

# Critérios da matriz BCP (PONTOS DE COMPLEXIDADE DE NEGÓCIOS.docx) usados no prompt da IA.
# O documento traz 4 descrições por dimensão para 5 tamanhos; a coluna de cada descrição
# foi inferida pela ordem do texto; os tamanhos sem descrição no documento usam critérios
# de extrapolação. Ajuste aqui se a matriz original indicar outra posição.
CRITERIA = {
    "business_rules": {
        "label": "Regras de negócio",
        "sizes": {
            "XS": "instruções diretas, fórmulas simples ou validações",
            "S": "processo iterativo com poucas fases/etapas e nenhum ponto de decisão",
            "M": "processo iterativo com poucas fases/etapas e poucos pontos de decisão",
            "L": "processo iterativo com muitas fases/etapas e/ou muitos pontos de decisão",
            "XL": "use quando a história exceder claramente o nível L",
        },
    },
    "interface_elements": {
        "label": "Elementos de interface (elementos que representam conceitos de negócio)",
        "sizes": {
            "XS": "adicionar/remover até 5 elementos estáticos em um contexto de negócio existente",
            "S": "adicionar/remover até 5 elementos estáticos em um novo contexto de negócio",
            "M": "adicionar/remover até 5 elementos dinâmicos em um novo contexto de negócio",
            "L": "use quando a história exceder claramente o nível M",
            "XL": "use para interfaces complexas com muitos elementos dinâmicos e sofisticados",
        },
    },
    "boundaries": {
        "label": "Integrações e fronteiras",
        "sizes": {
            "XS": "banco de dados e/ou UI não cruzam fronteiras",
            "S": "leitura, escrita ou troca de informação com um dispositivo físico",
            "M": "serviços de negócio remotos trocando informação perene",
            "L": "serviço de negócio remoto com troca de informação efêmera",
            "XL": "use quando a história exceder claramente o nível L",
        },
    },
}


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/options")
def options():
    current = uploads.limits()
    return jsonify({
        "scores": SCORES,
        "upload": {
            "max_images": current["max_images"],
            "max_image_mb": current["max_image_mb"],
            "max_request_mb": current["max_request_mb"],
            "accepted": current["accepted"],
        },
        "ai_available": bool(os.getenv("GEMINI_API_KEY")),
        "default_mode": _default_mode(),
        "visual_local_available": visual.available(),
    })


def _default_mode():
    mode = (os.getenv("BCP_DEFAULT_MODE") or "local").strip().lower()
    return mode if mode in MODES else "local"


@app.post("/api/imagens/analisar")
def analyze_images():
    """Modo local, etapa 1: analisa as telas no próprio servidor (sem rede) e devolve sugestões para revisão."""
    if not visual.available():
        return jsonify({
            "error": "A análise local de imagens não está instalada neste servidor. Instale as dependências do requirements.txt.",
            "code": "visual_unavailable",
        }), 503
    files = [storage for storage in request.files.getlist("images") if storage and storage.filename]
    if not files:
        return jsonify({"error": "Anexe ao menos uma imagem para analisar.", "code": "invalid_upload", "files": []}), 400
    images, errors = uploads.validate_images(files)
    if errors:
        return jsonify({
            "error": "Algumas imagens não puderam ser aceitas. Corrija e tente novamente.",
            "code": "invalid_upload",
            "files": errors,
        }), 400
    result = visual.analyze(images, (request.form.get("story") or "").strip())
    return jsonify(result)


@app.post("/api/historia/arquivo")
def extract_story_file():
    """Lê uma história em DOCX, TXT ou PDF e devolve o texto para o campo. Nada é guardado nem registrado."""
    storage = request.files.get("file")
    if not storage or not storage.filename:
        return jsonify({"error": "Escolha um arquivo DOCX, TXT ou PDF.", "code": "invalid_story_file"}), 400
    data = storage.read(story_files.MAX_FILE_BYTES + 1)
    try:
        text = story_files.extract(storage.filename, data)
    except story_files.StoryFileError as error:
        return jsonify({"error": str(error), "code": "invalid_story_file"}), 400
    truncated = len(text) > MAX_STORY_CHARS
    return jsonify({"text": text[:MAX_STORY_CHARS], "truncated": truncated, "chars": len(text)})


@app.errorhandler(413)
def payload_too_large(_error):
    limit = uploads.limits()["max_request_mb"]
    return jsonify({
        "error": f"O envio ultrapassa o limite total de {limit:g} MB. Reduza a quantidade ou o tamanho das imagens.",
        "code": "payload_too_large",
    }), 413


@app.post("/api/calculate")
def calculate():
    payload = request.get_json(silent=True) or {}
    selections = payload.get("selections") or {}

    invalid_categories = [category for category in CATEGORIES if selections.get(category) not in SCORES]
    if invalid_categories:
        return jsonify({"error": "Selecione um tamanho válido para todas as categorias."}), 400

    return jsonify(_score(selections))


def _score(sizes):
    values = {category: SCORES[sizes[category]] for category in CATEGORIES}
    return {"sizes": {category: sizes[category] for category in CATEGORIES}, "values": values, "total": sum(values.values())}


def _ai_error(status, code, message):
    return jsonify({"error": message, "code": code, "can_retry": True, "can_text_only": True}), status


def _read_classify_request():
    if request.mimetype == "multipart/form-data":
        form = request.form
        review = form.get("visual_review")
        try:
            review = json.loads(review) if review else None
        except json.JSONDecodeError:
            review = "invalid"
        return {
            "story": (form.get("story") or "").strip(),
            "mode": form.get("mode"),
            "text_only": form.get("text_only") == "1",
            "image_count": form.get("image_count", 0),
            "visual_review": review,
            "files": [storage for storage in request.files.getlist("images") if storage and storage.filename],
        }
    payload = request.get_json(silent=True) or {}
    return {
        "story": str(payload.get("story") or "").strip(),
        "mode": payload.get("mode"),
        "text_only": False,
        "image_count": payload.get("image_count", 0),
        "visual_review": payload.get("visual_review"),
        "files": [],
    }


def _bounded_count(value):
    try:
        return min(max(int(value), 0), uploads.MAX_IMAGES)
    except (TypeError, ValueError):
        return 0


@app.post("/api/classificar")
def classify():
    data = _read_classify_request()
    story, files, text_only = data["story"], data["files"], data["text_only"]
    mode = data["mode"] if data["mode"] in MODES else _default_mode()

    if len(story) < 20:
        return jsonify({"error": "Descreva a história com pelo menos 20 caracteres."}), 400
    if len(story) > MAX_STORY_CHARS:
        return jsonify({"error": "A descrição deve ter no máximo 70.000 caracteres."}), 400

    api_key = os.getenv("GEMINI_API_KEY")
    if mode == "inteligente" and not api_key:
        return jsonify({
            "error": "O modo inteligente precisa da IA, que não está configurada neste servidor. Use o modo local.",
            "code": "ai_unavailable", "can_retry": False, "can_text_only": False, "can_use_local": True,
        }), 503

    if files and not text_only and mode == "local":
        return jsonify({
            "error": "No modo local, as imagens são analisadas e revisadas antes do cálculo.",
            "code": "review_required",
        }), 400

    images = []
    if files and not text_only:
        images, errors = uploads.validate_images(files)
        if errors:
            return jsonify({
                "error": "Algumas imagens não puderam ser aceitas. Corrija e tente novamente.",
                "code": "invalid_upload",
                "files": errors,
            }), 400

    review = None
    if mode == "local" and data["visual_review"] is not None and not text_only:
        review, error = merge.sanitize_review(data["visual_review"])
        if error:
            return jsonify({"error": error, "code": "invalid_review"}), 400

    attached = len(files) if files else _bounded_count(data["image_count"])
    images_info = {"attached": attached, "analyzed": 0, "ignored": attached if text_only else 0}

    if images:
        try:
            classification, visual_result = _classify_multimodal(api_key, story, images)
        except AI_ERRORS as error:
            # Nunca registrar a história, as imagens ou o nome dos arquivos.
            app.logger.warning("Falha na análise multimodal (%d imagens): %s", len(images), type(error).__name__)
            return _ai_error(502, "ai_failed", "Não foi possível analisar a história e as imagens agora.")
        images_info["analyzed"] = sum(screen["status"] == "analisada" for screen in visual_result["screens"])
        return jsonify(_build_result(story, classification, "ia", classification, "multimodal", images_info, visual_result))

    engine_output, source = None, "local"
    if mode == "inteligente":
        try:
            engine_output, source = _classify_with_ai(api_key, story), "ia"
        except AI_ERRORS as error:
            app.logger.warning("Falha na classificação BCP pela IA; usando cálculo local: %s", type(error).__name__)
    analysis_mode = "textual"
    if engine_output is None:
        engine_output = analyze_locally(story)
        if review is not None:
            engine_output["interface_elements"] = merge.apply_review(engine_output["interface_elements"], review)
            analysis_mode = "local_visual"
            images_info = {
                "attached": max(attached, len(review["screens"])),
                "analyzed": sum(screen["status"] == "analisada" for screen in review["screens"]),
                "ignored": 0,
            }
        classification = {
            category: {"tamanho": engine_output[category]["size"], "justificativa": engine_output[category]["technical_justification"]}
            for category in CATEGORIES
        }
    else:
        classification = engine_output

    return jsonify(_build_result(story, classification, source, engine_output, analysis_mode, images_info, review=review))


def _build_result(story, classification, source, engine_output, mode, images_info, visual=None, review=None):
    result = _score({category: classification[category]["tamanho"] for category in CATEGORIES})
    result["justifications"] = {category: classification[category]["justificativa"] for category in CATEGORIES}
    result["criteria"] = {category: CRITERIA[category]["sizes"][result["sizes"][category]] for category in CATEGORIES}
    result["source"] = source
    result["analysis"] = build_analysis(
        story, result["sizes"], result["values"], result["total"], result["criteria"], source, engine_output,
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash") if source == "ia" else None,
        mode=mode, images_info=images_info, visual=visual, review=review,
    )
    # Distribuição por especialidade: sempre pelo extrator local determinístico (D7), sobre os pontos já calculados.
    local_engine = engine_output if source == "local" else analyze_locally(story)
    result["analysis"]["distribution"] = distribution.build(local_engine, result["values"], review=review, visual=visual)
    result["analysis"]["objective"] = build_objective(local_engine)
    return result


@app.post("/api/distribuicao/validar")
def validate_distribution():
    """Aplica percentuais validados pela Engenharia. O total BCP nunca muda; devolve o registro do ajuste."""
    payload = request.get_json(silent=True) or {}
    justification = payload.get("justification")
    responsible = payload.get("responsible") or ""
    if not isinstance(justification, str) or len(justification.strip()) < 15:
        return jsonify({"error": "Justifique o ajuste com pelo menos 15 caracteres.", "code": "invalid_adjustment"}), 400
    if not isinstance(responsible, str):
        return jsonify({"error": "Responsável inválido.", "code": "invalid_adjustment"}), 400
    try:
        validated, changes = distribution.engine.apply_adjustments(payload.get("dimensions"), payload.get("adjustments"))
    except distribution.engine.AdjustmentError as error:
        return jsonify({"error": str(error), "code": "invalid_adjustment"}), 400
    sizes = payload.get("sizes") if isinstance(payload.get("sizes"), dict) else {}
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "responsible": responsible.strip()[:80],
        "justification": justification.strip()[:500],
        "changes": changes,
        "catalog_version": distribution.CATALOG_VERSION,
    }
    return jsonify({"validated": distribution.present(validated, {k: str(v)[:2] for k, v in sizes.items()}), "record": record})


def _text_prompt(story, visual=False):
    factor_example = '{"descricao": "...", "tipo": "fato", "trecho": "..."' + (', "fonte": "texto"' if visual else "") + "}"
    example = ",\n".join(
        f'  "{category}": {{"tamanho": "XS", "justificativa": "...", '
        f'"fatores": [{factor_example}]}}'
        for category in CATEGORIES
    )
    return f"""Classifique a história de usuário abaixo segundo a matriz BCP.

História:
{story}

Retorne somente JSON válido neste formato exato:
{{
{example}{"__VISUAL__" if visual else ""}
}}"""


def _classify_with_ai(api_key, story):
    parts = [{"text": _text_prompt(story)}]
    return _validate_classification(_call_gemini(api_key, _system_instruction(), parts))


def _classify_multimodal(api_key, story, images):
    system_instruction, parts = multimodal.build_request(story, images, _system_instruction(), _text_prompt(story, visual=True))
    raw = _call_gemini(api_key, system_instruction, parts, multimodal.MULTIMODAL_TIMEOUT)
    if not isinstance(raw, dict):
        raise ValueError("Resposta da IA fora do formato esperado")
    classification = _validate_classification({category: raw.get(category) for category in CATEGORIES})
    return classification, multimodal.validate_visual(raw.get("analise_visual"), images)


def _system_instruction():
    rubric = "\n\n".join(
        f"{CRITERIA[category]['label']} ({category}):\n"
        + "\n".join(f"- {size} ({SCORES[size]} BCP): {text}" for size, text in CRITERIA[category]["sizes"].items())
        for category in CATEGORIES
    )
    return f"""Você é especialista em métricas de software BCP. Classifique cada dimensão com um tamanho: XS, S, M, L ou XL.

{rubric}

Use apenas evidências presentes na história. Quando uma dimensão não estiver explícita, classifique como XS e explique a ausência de evidência. Não invente integrações, telas ou regras.

A justificativa deve ter uma frase curta, em linguagem de negócio.
Em "fatores", liste até 4 características da história que justificam o tamanho:
- "descricao": o fator em poucas palavras (ex.: "Decisão condicional no processo", "Integração com o SAP");
- "tipo": "fato" quando está escrito na história, "indicio" quando a história sugere sem afirmar, "inferencia" quando é uma conclusão sua;
- "trecho": cópia literal de um trecho da história que sustenta o fator, ou "" quando for inferência.
Use lista vazia quando não houver fatores."""


def _call_gemini(api_key, system_instruction, parts, timeout=30):
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"parts": parts}],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }
    request_data = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(request_data, timeout=timeout) as response:
        result = json.loads(response.read().decode("utf-8"))
    try:
        text = result["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise ValueError("Resposta da IA fora do formato esperado") from error


def _validate_classification(classification):
    if not isinstance(classification, dict) or set(classification) != set(CATEGORIES):
        raise ValueError("Categorias incompletas")

    validated = {}
    for category in CATEGORIES:
        item = classification[category]
        size = item.get("tamanho") if isinstance(item, dict) else None
        justification = item.get("justificativa") if isinstance(item, dict) else None
        size = size.strip().upper() if isinstance(size, str) else None
        if size not in SCORES:
            raise ValueError("Tamanho BCP inválido")
        if not isinstance(justification, str) or not justification.strip():
            raise ValueError("Justificativa BCP ausente")
        factors = item.get("fatores")
        validated[category] = {
            "tamanho": size,
            "justificativa": justification.strip(),
            "fatores": factors if isinstance(factors, list) else [],
        }
    return validated


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)

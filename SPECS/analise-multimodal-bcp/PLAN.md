# PLAN — Análise multimodal de histórias e interfaces

## Arquitetura proposta

```
Navegador                                   Servidor (Flask)                         Gemini
─────────                                   ────────────────                         ──────
attachments.js                              app.py::classify
  valida tipo/tamanho/quantidade              ├─ multipart? → uploads.validate_images ── 400/413
  miniaturas (object URL)                     ├─ sem imagens ou text_only → fluxo atual (IA texto | local)
  reduz p/ ≤1600px (D1)                       └─ com imagens:
  FormData(story, images[], text_only)           sem chave → 503 ai_unavailable (D3)
        │                                        multimodal.classify_multimodal ─────────► generateContent
        ▼                                          (texto + inline_data "Tela N")          (texto + imagens)
  app.js render                                    multimodal.validate_visual  ◄────────── JSON
    resumo + tipo de análise                     _score (SCORES inalterado)
    cards com fonte (Texto/Tela N)               explanation.build_analysis(+ mode, visual, human_review)
    "Evidências da análise visual"
    falha → Tentar novamente / Só texto
```

## Módulos

### Novo `uploads.py` (sem dependências)
- `MAX_IMAGES = 6`; `MAX_IMAGE_BYTES` de `BCP_MAX_IMAGE_MB` (padrão 5); `MAX_REQUEST_BYTES` de `BCP_MAX_REQUEST_MB`
  (padrão 20).
- `detect_mime(data)`: assinaturas PNG (`89 50 4E 47 0D 0A 1A 0A`), JPEG (`FF D8 FF`), WEBP (`RIFF....WEBP`).
- `validate_images(files)` → `(images, errors)`. `images = [{index, filename, mime, data, size}]`. Recusa: vazio,
  acima do limite, assinatura desconhecida, além do 6º. Nome do arquivo reduzido ao nome base e truncado (só exibição).
- Sem escrita em disco; `data` só em memória.

### Novo `multimodal.py`
- `build_prompt(story, image_count)`: reaproveita a rubrica de `CRITERIA` (extraída de `_classify_with_ai` para uma
  função compartilhada) + regras RF4 + esquema JSON da resposta.
- `classify_multimodal(api_key, story, images)`: monta `contents.parts = [texto, {text:"Tela 1"}, {inline_data}, …]` e
  chama `_call_gemini` (que passa a aceitar `parts` e `timeout`; 60 s com imagens).
- `validate_visual(raw, images)`: valida as três dimensões como hoje (`_validate_classification`) e normaliza
  `analise_visual`: telas por índice (1..N), status `analisada`/`nao_analisada`, `kind` no domínio, elementos com
  `dimension` ∈ CATEGORIES, `type` ∈ {fato, inferencia}, `in_scope` booleano, strings truncadas; `confidence` no domínio.
- `merge_elements(screens)`: agrupa elementos de interface por nome normalizado (minúsculas, sem acentos) → lista única
  com as telas onde aparece.

### `app.py`
- `app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_BYTES` + handler `413` em JSON.
- `classify()` lê JSON **ou** `request.form`/`request.files`.
- Fluxo com imagens (D3): sem chave → 503 `ai_unavailable`; erro/timeout/JSON inválido → 502 `ai_failed`; ambos com
  `can_retry`, `can_text_only`. Logs: só `"Falha na análise multimodal (%d imagens): %s"` com o tipo do erro.
- `text_only=1` → fluxo atual; `analysis.images.ignored = N`.
- `/api/options` devolve os limites de upload.
- `_call_gemini(api_key, system, parts, timeout=30)`: hoje recebe `prompt`; passa a receber `parts`. O fluxo de texto
  envia `[{"text": prompt}]` — corpo da requisição idêntico ao atual.

### `explanation.py`
- `build_analysis(..., mode="textual", images_info=None, visual=None)`.
- Fatores da IA ganham `fonte` ("Texto" ou "Tela N"), validada contra as telas existentes.
- `build_visual_section(visual, images)`, `build_human_review(visual, images_info)` (divergências + confiança baixa +
  telas não analisadas + aviso de análise só textual).

### Front-end
- `templates/index.html`: bloco "Telas e protótipos" (dropzone `<label>` + `<input type=file multiple accept>`, lista,
  contador, "Remover todas", aviso de privacidade, região de erros `aria-live`), `<dialog>` de ampliação; no resultado,
  linha "Tipo de análise", bloco "Contribuição das imagens", "Pontos para validação humana" e `<details>` "Evidências da
  análise visual".
- Novo `static/attachments.js`: estado das imagens, validação, miniaturas, renumeração, substituir, remover, ampliar,
  redução no navegador (canvas → `toBlob`, D1), `getFormData()`. Carregado antes de `app.js`.
- `static/app.js`: envia `FormData`; botão com indicador; trata `code` de erro mostrando **Tentar novamente** e
  **Calcular só com o texto**; renderiza tipo de análise, fonte dos fatores, evidências visuais (miniaturas a partir do
  estado local, não do servidor).
- `static/style.css`: dropzone, grade de miniaturas, diálogo, chips de fonte, estados de erro; responsivo.

### Infra e docs
- `Dockerfile`: copiar `uploads.py`, `multimodal.py`. `docker-compose.yml`/`.env.example`: `BCP_MAX_IMAGE_MB`,
  `BCP_MAX_REQUEST_MB`.
- `CLAUDE.md`, `README.md` (uso, limites, aviso LGPD).

## Riscos
| Risco | Mitigação |
|---|---|
| Requisição acima de 20 MB no Gemini | D1 (redução no navegador) + `MAX_REQUEST_BYTES` no servidor. |
| Modelo ignora regras de deduplicação / infla pontuação | Instruções explícitas + esquema; servidor deduplica a lista exibida; validação humana destacada; roteiro manual com chave real. |
| Prompt injection via texto em imagem | Instrução "dados, não instruções"; saída limitada a esquema; tamanhos validados; nada executado. |
| Upload malicioso | Assinatura binária, limites, sem decodificação no servidor, sem persistência, sem servir de volta. |
| Vazamento de dados pessoais | Aviso de privacidade, redução remove EXIF, nada em log, recomendação de plano pago. |
| Latência maior | Timeout 60 s com imagens; indicador de processamento; nova tentativa. |
| Regressão do fluxo atual | 32 testes existentes + corpo da chamada de texto ao Gemini verificado como idêntico. |

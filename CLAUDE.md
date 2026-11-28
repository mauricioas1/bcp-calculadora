# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Visão geral

MVP de calculadora de Pontos de Complexidade de Negócios (BCP). Back-end em Flask (`app.py`, `local_classifier.py`, `explanation.py`, `uploads.py`, `multimodal.py` e os pacotes `visual/` e `distribution/`) e front-end em HTML/CSS/JS puro (`templates/index.html`, `static/attachments.js`, `static/review.js`, `static/distribution.js`, `static/app.js`, `static/style.css`). Não há etapa de build, banco de dados nem autenticação. A metodologia de pontuação vem do documento `PONTOS DE COMPLEXIDADE DE NEGÓCIOS.docx`.

Identidade visual da Roadcard (tirada de roadcard.com.br): logo em `static/img/roadcard-logo.svg`, paleta nas variáveis de `:root` em `static/style.css` (`--ink`/`--navy` marinhos, `--brand` #0046B0, `--brand-bright` ciano #1DAEFF, `--dim-*` por dimensão; o ciano usa texto escuro via `--dim-text`), títulos em Plus Jakarta Sans e texto em DM Sans. Use as variáveis em vez de cores fixas.

Todos os textos exibidos ao usuário, mensagens de erro, prompts da IA e parte dos nomes da API estão em português do Brasil — mantenha novos textos em português.

## Comandos

```bash
# Local (desenvolvimento)
python -m venv .venv
.venv\Scripts\activate          # Windows; source .venv/bin/activate no Linux
pip install -r requirements.txt # inclui OpenCV, onnxruntime e RapidOCR (~300 MB)
python app.py                   # http://localhost:5000

# Testes (unittest da biblioteca padrão; ~40 s porque os testes visuais rodam o OCR real)
python -m unittest discover -s tests -v
python -m unittest tests.test_explanation.FactorsTest.test_e8_snippets_are_literal_substrings   # um teste
python -m unittest tests.test_visual.ReviewMergeTest                                            # sem OCR, rápido

# Docker (produção usa waitress, ver Dockerfile)
docker compose up -d --build
docker compose logs -f
docker compose down
```

Não há linter nem formatador configurados. `app.py` roda com `debug=False`: alterações em `templates/` só aparecem depois de reiniciar o servidor.

## Modos de análise

- **Local (padrão)**: `local_classifier` para o texto; `visual/` (OCR + OpenCV) para imagens, com revisão obrigatória do usuário. Sem rede.
- **Inteligente**: Gemini via `urllib` para texto e imagens. Só com `GEMINI_API_KEY`; sem chave → 503 `ai_unavailable` com `can_use_local`.
- O modo vem no pedido (`mode`); sem ele vale `BCP_DEFAULT_MODE` (padrão `local`). **Com chave configurada, o texto NÃO vai para a IA a menos que `mode=inteligente`.** `/api/options` informa `ai_available`, `default_mode` e `visual_local_available`.

## Arquitetura

`POST /api/classificar` aceita JSON `{story, mode, visual_review?, image_count?}` ou `multipart/form-data` (`story`, `mode`, até 6 `images`, `text_only=1` + `image_count`). História: mínimo de 20 caracteres, máximo de 70.000 caracteres (`MAX_STORY_CHARS` em `app.py` e `app.js`, `maxlength` em `index.html`).

**Modo local com imagens (duas etapas):**
1. `POST /api/imagens/analisar` (multipart) → `uploads.validate_images` → `visual.analyze`: `preprocess.load` (Pillow, limite de 40 MP, EXIF, redução a 1600 px, tudo em memória) → `ocr.read` (RapidOCR com caminhos de modelo explícitos e download bloqueado; lock porque a sessão ONNX é compartilhada) → `components.detect` (heurísticas OpenCV da PoC) → `merge.annotate` (ids, `also_in` entre telas, `mentioned_in_story`/`type_in_story`). Devolve sugestões; nada fica guardado.
2. O navegador (`review.js`) mostra a revisão e envia `visual_review` (JSON, sem imagens) para `/api/classificar` com `mode=local`. `merge.sanitize_review` valida; `merge.apply_review` recalcula **só** Elementos de interface: por tipo, `max(menções no texto, elementos confirmados)`, telas "contexto" e elementos não marcados não contam, dinâmico só se marcado, tela "nova" vale como novo contexto. A decisão usa `local_classifier.decide_interface`, a mesma regra do texto puro. `analysis.mode = "local_visual"`.
- Mandar imagens para `/api/classificar` no modo local → 400 `review_required`.

**Modo inteligente com imagens:** `uploads.validate_images` → `_classify_multimodal` (uma chamada ao Gemini com `inline_data` "Tela N"; prompt de `multimodal.build_request`) → `multimodal.validate_visual`. Sem fallback local: erro da IA → 502 `ai_failed`; o front oferece "Tentar novamente" e "Calcular só com o texto".

O navegador (`attachments.js`) reduz as imagens para ≤ 1600 px antes de qualquer envio e manda nomes genéricos (`tela-N.webp`); os nomes reais só existem no navegador. Nomes de arquivo, textos lidos e rótulos nunca vão para a IA nem para o log.

Sem imagens, o fluxo segue três camadas:

1. **Motor** — decide o tamanho (XS a XL) por dimensão.
   - IA: `_classify_with_ai`, com prompt montado a partir de `CRITERIA`; `_validate_classification` exige `tamanho` e `justificativa` e aceita `fatores` opcionais.
   - Local: `local_classifier.analyze_locally` aplica regex sobre o texto normalizado (minúsculas, sem acentos, **1 caractere por caractere** para que as posições dos matches apontem para a história original) e limiares por dimensão. Cada padrão é `(regex, força)`; a força (`fato`/`indicio`) só afeta a apresentação. `UI_ELEMENT_TYPE_BY_PATTERN` dá o tipo de cada padrão de elemento (usado pela regra do `max`); a soma por tipo é igual à contagem total.
2. **Pontuação** — `_score()` converte tamanhos com `SCORES` (XS=1, S=2, M=3, L=5, XL=8). `POST /api/calculate` (tamanhos escolhidos à mão) usa a mesma função; a interface atual não chama mais esse endpoint.
3. **Explicação** — `explanation.build_analysis` gera o campo `analysis` (`mode`, `images`, resumo, distribuição %, fatores com trecho/fonte, `visual`, `human_review`, detalhes técnicos). Não altera tamanhos nem pontos.

A resposta mantém os campos legados (`sizes`, `values`, `total`, `justifications`, `criteria`, `source`) e acrescenta `analysis`. O front-end só renderiza `analysis`; a lógica de texto fica no back-end, onde é testada.

**Distribuição por especialidade** (`distribution/`): extensão que reparte os pontos já calculados entre Back-end e Front-end, sem alterar a matriz. `_build_result` chama `distribution.build` em todos os modos, sempre com o extrator local determinístico (no modo IA roda `analyze_locally` só para as evidências). `evidence.collect` converte sinais do texto, revisão visual e análise visual da IA em responsabilidades do catálogo (`catalog.py`, versionado); `engine.distribute` aplica a fórmula em décimos inteiros (B + F + U = T exato, percentuais por maior resto), a regra da camada ausente e a inferência proporcional; `present` gera textos e a memória de cálculo. `POST /api/distribuicao/validar` aplica ajustes (`engine.apply_adjustments`) e devolve o registro, mas a interface não o usa mais: a validação manual, o histórico de ajustes e a exportação JSON foram retirados da tela (a "Memória de cálculo" continua). Mudar peso do catálogo exige incrementar `CATALOG_VERSION` e atualizar os cenários de `tests/test_distribution.py`. Especialidades ficam em `SPECIALTIES` por camada; plataformas do cliente (web/android/ios) não duplicam BCP.

Pontos que só aparecem lendo vários arquivos:

- **Regras de classificação congeladas**: `tests/test_local_classifier.py::BASELINE` grava os tamanhos de histórias de referência. Mudar padrões ou limiares que decidem o tamanho quebra esse teste de propósito — só atualize o baseline com aprovação.
- **Imagens nunca mudam Regras de negócio nem Integrações** no modo local: campos obrigatórios e sistemas externos lidos nas telas viram fatores `indicio` e itens de `human_review` (agrupados por texto, sem telas de contexto).
- **Grupos só descritivos** (`EXCEPTION_PATTERNS`, `ALTERNATIVE_FLOW_PATTERNS`) viram fatores, mas não entram nos limiares.
- **`CRITERIA` (app.py) é texto de prompt**. O documento tem só 4 descrições por dimensão para 5 tamanhos; os tamanhos sem descrição têm uma instrução para a IA ("use quando..."). A versão mostrada ao usuário vem de `explanation.CRITERIA_DISPLAY`.
- **Fatores da IA não são confiáveis**: `sanitize_ai_factors` limita a 4, força `tipo` ao domínio, normaliza `fonte` ("Texto"/"Tela N" existente) e descarta `trecho` que não exista na história — exceto quando a fonte é uma tela.
- **Toda imagem enviada aparece no resultado** (`analisada` ou `nao_analisada`), nos dois modos.
- **Análise visual local é opcional em tempo de execução**: `visual.available()` testa os imports (inclui `OSError` de biblioteca de sistema ausente). Indisponível → `/api/imagens/analisar` 503 `visual_unavailable`; o texto continua funcionando. Os testes visuais são pulados nesse caso.
- `_call_gemini(api_key, system, parts, timeout)`: o corpo do fluxo só-texto está congelado em `tests/test_gemini_request.py`.
- Testes geram imagens em memória: `tests/images.py` (bytes mínimos para upload) e `tests/screens.py` (telas desenhadas com a fonte embutida do Pillow, portáveis para Docker). A IA é sempre simulada; roteiro com chave real em `SPECS/analise-multimodal-bcp/TESTS.md` (M-IA).
- **Importar história de arquivo**: `POST /api/historia/arquivo` (multipart `file`) → `story_files.extract` lê DOCX (zipfile + XML da biblioteca padrão), TXT (UTF-8/UTF-16/cp1252) ou PDF (`pypdf`, só texto selecionável), até 10 MB, em memória. Devolve `{text, truncated, chars}` cortado em `MAX_STORY_CHARS`; o front só preenche o textarea (o usuário revisa) e envia nome genérico `historia.<ext>`.
- **Objetivo da história** (`explanation.build_objective` → `analysis.objective`, chamado em `_build_result` com o motor local em todos os modos): se a descrição tiver os títulos "Informações principais" e "1. Contexto" (sem acento/maiúsculas, aceita `#`, `**`, `:`, `1)`, `1 -`), usa só o trecho entre eles (`kind: "secao"`); senão extrai persona/ação/benefício do formato "Como…, quero…, para…" (ou usa a primeira frase) e o escopo a partir dos sinais locais. Determinístico, sem IA; não muda o cálculo. O front mostra `#story-objective` abaixo do aviso de LGPD.
- **Sugestão de quebra** (`explanation.build_split_suggestion` → `analysis.split_suggestion`): recomenda dividir a história quando ≥ 2 dimensões dão XL (todos os modos) ou, no modo local, quando uma dimensão XL passa de `SPLIT_LIMITS` (decisões ≥ 12, elementos ≥ 21, sistemas ≥ 5). Só aviso: não muda tamanhos nem pontos. O front mostra o `#split-dialog`.
- **Distribuição %** usa maior resto para somar 100; em empates as porcentagens podem diferir em 1 ponto, por isso o resumo cita cada uma.
- Alterar uma dimensão exige atualizar `CATEGORIES` (app.py e explanation.py), `CRITERIA`, `LABELS`/`FACTOR_GROUPS`/`JUSTIFICATIONS` em `explanation.py`, os `data-category` em `index.html`, `CATEGORIES` em `app.js` e as cores `--dim-*`/`.dim-<categoria>` em `style.css`. Alterar tipos de elemento visual exige `visual.ELEMENT_TYPES`, `UI_ELEMENT_TYPE_BY_PATTERN`, `explanation.LOCAL_ELEMENT_LABELS` e `TYPES` em `review.js`.
- Todo texto vindo da história, das imagens ou da IA passa por `escapeHtml` nos scripts antes de ir para `innerHTML`.
- O histórico fica apenas na memória do navegador (array `stories`); recarregar a página o apaga.
- O Dockerfile copia arquivos explicitamente (`app.py`, `local_classifier.py`, `explanation.py`, `uploads.py`, `multimodal.py`, `story_files.py`, `visual/`, `distribution/`, `templates/`, `static/`) — novos módulos precisam ser adicionados a ele. O build roda um import de verificação da análise visual.
- Especificações: `SPECS/melhoria-visualizacao-bcp/`, `SPECS/analise-multimodal-bcp/` e `SPECS/analise-visual-local/` (inclui `POC.md` com as medições) e `SPECS/distribuicao-bcp-especialidades/`.

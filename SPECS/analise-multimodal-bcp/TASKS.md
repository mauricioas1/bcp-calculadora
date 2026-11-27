# TASKS — Análise multimodal de histórias e interfaces

Status: ✅ implementado (D1–D5 aprovadas). Pendências: verificação manual com pessoa e com chave real (ver Fase 5). Sem commit/push.

## Fase 0 — Rede de segurança
- [x] T0.1 Rodar os 32 testes atuais (linha de base verde).
- [x] T0.2 Teste que congela o corpo enviado ao Gemini no fluxo só-texto (`tests/test_gemini_request.py`).

## Fase 1 — Upload no servidor
- [x] T1.1 `uploads.py`: limites configuráveis, `detect_mime`, `validate_images` (inclui limite de 20 MB do Gemini em base64).
- [x] T1.2 `MAX_CONTENT_LENGTH` + handler 413 em JSON.
- [x] T1.3 `/api/options` com limites de upload.
- [x] T1.4 Testes `tests/test_uploads.py`.

## Fase 2 — Chamada multimodal
- [x] T2.1 Prompt compartilhado (`_system_instruction`, `_text_prompt`).
- [x] T2.2 `_call_gemini(api_key, system, parts, timeout)`; corpo do fluxo só-texto inalterado (T0.2 verde).
- [x] T2.3 `multimodal.py`: `build_request`, `validate_visual`, `merge_elements`.
- [x] T2.4 `classify()`: multipart, `text_only` + `image_count`, `ai_unavailable`/`ai_failed` (D3), logs sem dados.
- [x] T2.5 Testes `tests/test_multimodal.py` e `tests/test_api_multimodal.py`.

## Fase 3 — Explicação
- [x] T3.1 `build_analysis` com `mode`, `images`, `visual`, `human_review`; `fonte` nos fatores.
- [x] T3.2 Testes (em `tests/test_multimodal.py`).

## Fase 4 — Front-end
- [x] T4.1 `index.html`: área "Telas e protótipos", diálogo, blocos novos do resultado.
- [x] T4.2 `static/attachments.js`: estado, validação (incl. assinatura), miniaturas, substituir/remover, ampliar, redução (D1).
- [x] T4.3 `app.js`: `FormData`, indicador, falhas com Tentar novamente / Só texto, render multimodal.
- [x] T4.4 `style.css`: componentes novos, responsivo.
- [x] T4.5 Verificação headless 1280/375 px com imagens injetadas (B1–B8).

## Fase 5 — Fechamento
- [x] T5.1 Dockerfile, `.env.example`, `docker-compose.yml`, `README.md`, `CLAUDE.md`.
- [x] T5.2 Rodar todos os testes (74 OK).
- [x] T5.3 Code review.
- [x] T5.4 Matriz de critérios de aceite.
- [ ] T5.6 **Pendente (pessoa):** H1 teclado, H2 leitor de tela, H3 arrastar com mouse.
- [ ] T5.7 **Pendente (chave real):** roteiro M-IA de TESTS.md.
- [ ] T5.8 **Pendente (ambiente com Docker):** `docker compose up --build` — Docker não está instalado nesta máquina.

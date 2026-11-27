# TASKS — Análise visual local

Status: ✅ implementado (D1–D5 aprovadas). Pendências manuais abaixo. Sem commit/push.

## Fase 0 — Base
- [x] T0.1 PoC com OpenCV + RapidOCR + Pillow (`POC.md`).
- [x] T0.2 74 testes atuais verdes antes de começar.
- [x] T0.3 Telas sintéticas geradas em teste (`tests/screens.py`, fonte embutida do Pillow).

## Fase 1 — Pacote `visual/`
- [x] T1.1 `preprocess.py` (decode em memória, limite de 40 MP, EXIF, transparência, redução a 1600 px).
- [x] T1.2 `ocr.py` (lazy, lock, modelos empacotados, download bloqueado, falha vira limitação).
- [x] T1.3 `components.py` (regras da PoC + filtros de contadores, percentuais e chips; confiança por regra).
- [x] T1.4 Vocabulário (ficou dentro de `components.py`, não em arquivo separado) e `merge.py` (anotação, `sanitize_review`, `apply_review`).
- [x] T1.5 `available()` com degradação (ImportError/OSError).

## Fase 2 — API
- [x] T2.1 `POST /api/imagens/analisar`.
- [x] T2.2 `/api/classificar` com `mode` e `visual_review`; imagens no modo local → `review_required`.
- [x] T2.3 `/api/options` com `ai_available`, `default_mode`, `visual_local_available`; `BCP_DEFAULT_MODE`.
- [x] T2.4 `local_classifier`: `decide_interface` (regra única) e contagem por tipo; baseline intacto.
- [x] T2.5 `explanation`: modo `local_visual`, fatores com fonte, indícios agrupados, limitações, contribuição.

## Fase 3 — Front-end
- [x] T3.1 Seletor de modo (inteligente desabilitado sem chave) e aviso de privacidade por modo.
- [x] T3.2 `review.js`: considerar, tipo, rótulo, dinâmico, adicionar/remover, tipo da tela.
- [x] T3.3 `app.js`: duas etapas, recálculo, invalidação quando as imagens mudam, "Usar o modo local".
- [x] T3.4 CSS responsivo.

## Fase 4 — Infra e docs
- [x] T4.1 `requirements.txt` (versões fixadas), `Dockerfile` (`visual/`, `libgomp1`, import de verificação), `.env.example`, `docker-compose.yml`.
- [x] T4.2 README: instalação Windows e Docker, modos, limitações, tempos, privacidade.
- [x] T4.3 `CLAUDE.md`.

## Fase 5 — Fechamento
- [x] T5.1 112 testes automatizados verdes.
- [x] T5.2 Verificação headless 1280/375 px com OCR real (revisão e resultado).
- [x] T5.3 Code review.
- [x] T5.4 Matriz de critérios de aceite.
- [ ] H1 **Pendente (pessoa):** teclado e leitor de tela no painel de revisão.
- [ ] H2 **Pendente (pessoa):** telas reais do time — medir quantas correções foram necessárias por tela.
- [ ] H3 **Pendente (máquina com Docker):** `docker compose up --build` (Docker não está instalado aqui).

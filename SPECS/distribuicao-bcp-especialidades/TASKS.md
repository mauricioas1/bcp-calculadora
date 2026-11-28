# TASKS — Distribuição da Complexidade por Especialidade

Status: ✅ implementado (D1–D7 aprovadas). Pendências humanas abaixo. Sem commit/push.

## Fase 0 — Base
- [x] T0.1 Protótipo da fórmula sobre o extrator atual (exemplos da SPEC RF4).
- [x] T0.2 112 testes atuais verdes antes de começar.

## Fase 1 — Motor (`distribution/`)
- [x] T1.1 `catalog.py` (16 responsabilidades, pesos, fundamentos, especialidades por camada, versão).
- [x] T1.2 `evidence.py` (texto, revisão visual, análise visual da IA; força e fontes; sem dupla contagem).
- [x] T1.3 `engine.py` (fórmula em décimos, camada ausente, inferência, maior resto, ajustes).
- [x] T1.4 Textos e memória de cálculo (em `distribution/__init__.py`, função `present`).
- [x] T1.5 Testes do motor.

## Fase 2 — API
- [x] T2.1 `analysis.distribution` nos modos textual, local_visual e multimodal.
- [x] T2.2 `POST /api/distribuicao/validar` com sanitização.
- [x] T2.3 Testes de API.

## Fase 3 — Front-end
- [x] T3.1 Seção, cards, barra, tabela, responsabilidades, aviso.
- [x] T3.2 "Memória de cálculo".
- [x] T3.3 Validação: ajuste por dimensão, justificativa, calculado × validado, trilha, exportação JSON; histórico mostra a divisão.
- [x] T3.4 CSS responsivo com a identidade Roadcard.

## Fase 4 — Fechamento
- [x] T4.1 README e CLAUDE.md.
- [x] T4.2 Testes; verificação headless (checkout PIX com validação, só back-end, sem evidência, 375 px).
- [x] T4.3 Code review: corrigidos coluna "Base" após validação, `distribution/` ausente do Dockerfile (agora coberto por `tests/test_packaging.py`) e linha sem efeito no JS.
- [ ] H1 **Pendente (Engenharia):** revisar os pesos do catálogo e versionar.
- [ ] H2 **Pendente (pessoa):** teclado e leitor de tela no painel de validação.
- [ ] H3 **Pendente (máquina com Docker):** `docker compose up --build`.

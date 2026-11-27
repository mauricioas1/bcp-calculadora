# TASKS — Distribuição da Complexidade por Especialidade

Status: ⏸ aguardando aprovação (D1–D7 da SPEC). Protótipo da fórmula validado fora do projeto.

## Fase 0 — Base
- [x] T0.1 Protótipo da fórmula sobre o extrator atual (exemplos da SPEC RF4).
- [ ] T0.2 Rodar os 112 testes atuais (linha de base).

## Fase 1 — Motor (`distribution/`)
- [ ] T1.1 `catalog.py` (responsabilidades, pesos, fundamentos, especialidades, versão).
- [ ] T1.2 `evidence.py` (texto, revisão visual, análise visual da IA; força e fontes; sem dupla contagem).
- [ ] T1.3 `engine.py` (fórmula, décimos, camada ausente, inferência, maior resto, ajustes).
- [ ] T1.4 `explain.py` (justificativa, responsabilidades, memória de cálculo, validação humana).
- [ ] T1.5 Testes unitários do motor.

## Fase 2 — API
- [ ] T2.1 `analysis.distribution` nos modos textual, local_visual e multimodal.
- [ ] T2.2 `POST /api/distribuicao/validar` com sanitização.
- [ ] T2.3 Testes de API.

## Fase 3 — Front-end
- [ ] T3.1 Seção, cards, barra, tabela, responsabilidades, aviso.
- [ ] T3.2 "Memória de cálculo".
- [ ] T3.3 Validação: ajuste por dimensão, justificativa, calculado × validado, trilha, exportação JSON.
- [ ] T3.4 CSS responsivo com a identidade Roadcard.

## Fase 4 — Fechamento
- [ ] T4.1 README e CLAUDE.md.
- [ ] T4.2 Todos os testes; verificação headless 1280/375 px.
- [ ] T4.3 Code review; matriz de critérios de aceite. **Sem commit/push.**

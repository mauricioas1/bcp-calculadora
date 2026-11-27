# TASKS — Melhoria da visualização do resultado BCP

Status: ✅ concluído (D1, D2 e D3 aprovadas). Sem commit/push.

## Fase 0 — Rede de segurança
- [x] T0.1 Criar `tests/fixtures.py` com ~8 histórias de referência (curta sem evidência, só integração, só dispositivo,
      só interface, regras com decisões, história completa, texto acentuado, lista numerada).
- [x] T0.2 Criar `tests/test_local_classifier.py::test_sizes_unchanged` gravando os `sizes` e `total` **atuais** de cada
      fixture. Rodar e confirmar verde antes de qualquer refatoração.

## Fase 1 — Motor local (sem mudar decisões)
- [x] T1.1 Normalização com mapa de posições (texto normalizado alinhado à história original).
- [x] T1.2 Marcar cada padrão com força `fato`/`indicio`.
- [x] T1.3 Adicionar grupos descritivos `EXCEPTION_PATTERNS` e `ALTERNATIVE_FLOW_PATTERNS` (D3).
- [x] T1.4 Implementar `analyze_locally` (size, signals, indicators, technical_justification).
- [x] T1.5 Reescrever `classify_locally` como invólucro; rodar T0.2 (deve continuar verde).

## Fase 2 — Camada de explicação
- [x] T2.1 `explanation.py`: `LEVELS`, `distribution`, `main_dimensions`.
- [x] T2.2 `extract_snippet`.
- [x] T2.3 `build_factors` (local) e `sanitize_ai_factors` (IA).
- [x] T2.4 `build_justification` com templates por dimensão/tamanho e mensagem de ausência de evidência.
- [x] T2.5 `build_summary` e `build_analysis`.
- [x] T2.6 Testes de `tests/test_explanation.py`.

## Fase 3 — Integração no back-end
- [x] T3.1 `app.py::classify` anexa `analysis`; campos atuais preservados.
- [x] T3.2 Prompt e validador da IA com `fatores` opcionais (D2).
- [x] T3.3 Dockerfile copia `explanation.py`.
- [x] T3.4 Testes de `tests/test_api.py` (motor local e IA simulada).

## Fase 4 — Front-end
- [x] T4.1 `index.html`: resumo executivo, cards reestruturados, `<details>`; remover `aside` (D1).
- [x] T4.2 `app.js`: `renderSummary`, `renderDimension`, `renderTechnicalDetails`; remover `SIZE_SCALE` e
      `renderResult` posicional; manter histórico.
- [x] T4.3 `style.css`: cores por dimensão, barra, chips, `details`, responsivo.
- [~] T4.4 Verificação em 1280px e 375px feita por captura de tela (headless). **Pendente:** navegação por teclado e
      leitor de tela, que precisam de verificação humana (itens M3–M5 de TESTS.md).

## Fase 5 — Fechamento
- [x] T5.1 Rodar `python -m unittest discover -s tests` e anexar saída.
- [x] T5.2 Revisão de código (correção, escape de HTML, regressão de tamanhos, textos).
- [x] T5.3 Validar critérios de aceite da SPEC §7 um a um.
- [x] T5.4 Atualizar `CLAUDE.md` e `README.md`.
- [x] T5.5 Relatório final: arquivos modificados + evidências. **Sem commit/push.**

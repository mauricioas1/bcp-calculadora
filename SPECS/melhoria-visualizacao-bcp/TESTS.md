# TESTS — Melhoria da visualização do resultado BCP

Framework: `unittest` (biblioteca padrão; sem novas dependências).
Comando: `python -m unittest discover -s tests -v`

Situação atual: o projeto **não possui testes**. Todos abaixo são novos.

## 1. Regressão do motor — `tests/test_local_classifier.py`
| ID | Caso | Esperado |
|---|---|---|
| R1 | Cada fixture de referência | `sizes` e `total` iguais aos gravados antes da refatoração. |
| R2 | `classify_locally` | Mesmo formato de antes: `{categoria: {tamanho, justificativa}}`. |
| R3 | Padrões descritivos (exceção, fluxo alternativo) em história sem outras regras | Tamanho de regras de negócio não muda. |
| R4 | História acentuada ("Se a condição não for válida…") | Posições do match recortam o trecho correto no texto original. |

## 2. Explicação — `tests/test_explanation.py`
| ID | Caso | Esperado |
|---|---|---|
| E1 | `distribution({1,2,5})` | Soma = 100; valores 13/25/62 (maior resto). |
| E2 | `distribution` com terços (1,1,1) | Soma = 100 (34/33/33). |
| E3 | `main_dimensions` com máximo único | Uma dimensão. |
| E4 | `main_dimensions` com empate | Duas dimensões; resumo cita as duas. |
| E5 | Todas iguais | Resumo "distribuída igualmente". |
| E6 | `LEVELS` | XS mínima, S baixa, M moderada, L alta, XL muito alta. |
| E7 | Fatores | `tipo` ∈ {fato, indicio, inferencia}; no máximo 4 por dimensão. |
| E8 | Trechos | Todo `trecho` é substring literal da história. |
| E9 | Linguagem | Justificativa e fatores da visão principal não casam `\d+\s+(indício|ocorrência|termo)` nem contêm "Encontrado:". |
| E10 | Sem evidência | `no_evidence = true` e justificativa informa a ausência. |
| E11 | Justificativas individualizadas | As três justificativas de uma análise são diferentes entre si. |
| E12 | Fatores da IA | `tipo` inválido → `indicio`; trecho inexistente na história → descartado; resposta sem `fatores` → lista vazia sem erro. |
| E13 | Detalhes técnicos (local) | Contêm palavras-chave, indicadores com regra, critério e justificativa técnica. |

## 3. API — `tests/test_api.py` (Flask test client)
| ID | Caso | Esperado |
|---|---|---|
| A1 | `/api/classificar` sem chave | 200, `source = local`, `analysis` presente e completo. |
| A2 | Campos legados | `sizes`, `values`, `total`, `justifications`, `criteria`, `source` continuam presentes. |
| A3 | Consistência | `analysis.summary.total == total`; `dimensions[x].points == values[x]`; `size == sizes[x]`. |
| A4 | IA simulada (monkeypatch de `_call_gemini`) com fatores | `source = ia`; fatores sanitizados. |
| A5 | IA simulada falhando | Cai no motor local (`source = local`). |
| A6 | Validações existentes | < 20 caracteres → 400; > 10.000 palavras → 400. |
| A7 | `/api/calculate` | Comportamento inalterado. |
| A8 | Página `/` | Contém `<details`, região `aria-live`, contêiner do resumo e os 3 cards; não contém `aside.result-panel` (se D1). |

## 4. Verificação manual (front-end)
Sem infraestrutura de testes JS no projeto; validação manual com evidência (captura de tela) nos itens abaixo.

- [ ] M1 Desktop 1280px: resumo no topo, barra proporcional, cards lado a lado.
- [ ] M2 Mobile 375px: cards empilhados, barra e legenda legíveis, sem rolagem horizontal.
- [ ] M3 "Detalhes da análise" recolhido por padrão; abre/fecha com Enter/Espaço.
- [ ] M4 Navegação por Tab percorre botão, `summary` dos detalhes; foco visível.
- [ ] M5 Barra tem `aria-label` com as porcentagens; legenda textual presente.
- [ ] M6 História contendo `<script>alert(1)</script>` é exibida como texto, sem executar.
- [ ] M7 Tabela de pontuação não aparece dentro dos cards.
- [ ] M8 Histórico da sessão continua somando corretamente.

# PLAN — Melhoria da visualização do resultado BCP

## Diagnóstico da arquitetura atual

| Camada | Arquivo | Papel hoje |
|---|---|---|
| Motor local | `local_classifier.py` | `_business_rules`, `_interface`, `_boundaries` calculam sinais por regex, aplicam limiares e já devolvem **texto pronto** ("Encontrado: N indício(s)…"). Sinais e apresentação estão acoplados. |
| Motor IA | `app.py::_classify_with_ai` | Devolve só `{tamanho, justificativa}`. |
| Orquestração | `app.py::classify` | Escolhe o motor (IA → fallback local), chama `_score`, anexa `justifications`, `criteria`, `source`. |
| Critérios | `app.py::CRITERIA` | Texto da matriz por tamanho. |
| Apresentação | `static/app.js::renderDetails` | Monta HTML do card com `escapeHtml`; repete `SIZE_SCALE` em cada card; `renderResult` preenche o painel lateral por posição. |
| Layout | `templates/index.html`, `static/style.css` | `.workspace` = grid (form com cards + `aside.result-panel`). |
| Testes | — | Inexistentes. |

Causa raiz: o motor local produz a explicação final como string. Não há estrutura (fatores, trechos, indicadores) que a
interface possa apresentar em níveis diferentes.

## Abordagem

Separar **sinais** (motor) de **explicação** (nova camada) e de **apresentação** (front).

```
história ──► motor (local | IA) ──► sinais estruturados ──► explanation.build_analysis() ──► JSON `analysis` ──► app.js (render)
                     │                                             ▲
                     └──── tamanhos (inalterados) ──► _score ──────┘
```

### 1. `local_classifier.py` — expor sinais sem mudar a decisão
- Nova função `analyze_locally(story)` → por dimensão: `size`, `signals` (por grupo: ocorrências, termos, posições no
  texto), `indicators` (nome, valor, limiar aplicado) e `technical_justification` (a string atual).
- `classify_locally(story)` passa a ser um invólucro de `analyze_locally` e devolve exatamente o mesmo formato de hoje.
- Limiares e listas de padrões existentes **não mudam**. Um teste de regressão congela `sizes` de histórias de referência
  antes da refatoração.
- Cada padrão ganha uma marcação de força (`fato` | `indicio`) para classificar o fator. Ex.: `\bsap\b` → fato;
  `\bquando\b` → indício.
- Novos grupos **descritivos** (D3): `EXCEPTION_PATTERNS`, `ALTERNATIVE_FLOW_PATTERNS` — entram em `signals`, nunca nos
  limiares.
- Normalização com mapa de posições: o texto normalizado é gerado caractere a caractere a partir da história em NFC, de
  modo que o índice de um match aponte para a mesma posição na história original. Isso permite recortar o trecho literal.

### 2. Novo módulo `explanation.py` — linguagem natural
- `LEVELS = {"XS": "complexidade mínima", …}`.
- `distribution(values)` — porcentagens por maior resto (soma 100). Total 0 não ocorre (mínimo 3), mas é tratado.
- `main_dimensions(values)` — lista das dimensões com maior pontuação.
- `extract_snippet(story, start, end)` — devolve a frase (separadores `.!?;` e quebra de linha) que contém o match,
  limitada a ~140 caracteres com reticências.
- `build_factors(dimension, signals, story)` — converte grupos de sinais em até 4 fatores de negócio, priorizando
  `fato` sobre `indicio`, um fator por grupo, com trecho literal. Ex.: grupo `decision` → "Decisão condicional".
- `build_justification(dimension, size, factors)` — 1 frase por template, ligada ao critério do tamanho, sem números de
  ocorrências.
- `build_summary(...)` — templates:
  - dimensão principal única: "A maior parte da complexidade está em {dim} ({pct}%), classificada como {size} —
    {nível}."
  - empate: "A complexidade está dividida entre {A} e {B} ({pct}% cada)."
  - todas iguais: "A complexidade está distribuída igualmente entre as três dimensões."
  - frase extra quando ≥ 1 dimensão sem evidência: "Faltam informações sobre {dims}; elas foram classificadas no nível
    mínimo."
- `build_analysis(story, sizes, values, total, engine_output, source)` → objeto `analysis` da SPEC §6.
- Para o motor IA: fatores vêm da IA (D2), validados — `tipo` fora do domínio vira `indicio`; `trecho` que não é
  substring (case-insensitive, espaços normalizados) da história é descartado.

### 3. `app.py`
- `classify` passa a anexar `result["analysis"] = build_analysis(...)`. Campos atuais permanecem.
- `_classify_with_ai`: prompt pede `fatores` opcionais (D2); `_validate_classification` mantém as regras atuais e
  sanitiza `fatores` (máx. 4, strings curtas).
- Dockerfile: copiar `explanation.py`.

### 4. Front-end
- `index.html`: a seção "Onde está a complexidade?" passa a conter, nesta ordem: resumo executivo (`#summary`,
  `aria-live="polite"`, oculto até o primeiro cálculo) → grade de cards → `<details class="analysis-details">`.
  Com D1 aprovada, o `aside.result-panel` sai e a grade `.workspace` vira coluna única.
- Card: cabeçalho (número, nome, selo de tamanho com cor da dimensão), linha "M · 3 BCP · complexidade moderada",
  justificativa, lista "Principais fatores" (com rótulo discreto Fato/Indício/Inferência e trecho entre aspas),
  rodapé "Critério BCP: …".
- `app.js`: `renderSummary`, `renderDimension`, `renderTechnicalDetails`, todos montando HTML com `escapeHtml`. Remove
  `SIZE_SCALE`, `renderResult` posicional e o uso de `#result-copy`. Histórico inalterado.
- `style.css`: variáveis `--dim-rules`, `--dim-ui`, `--dim-int` (tons derivados da paleta atual: verde, laranja e um
  azul-acinzentado), barra empilhada, chips de tipo de fator, `details` estilizado, ajustes em `@media (max-width:800px)`.

### 5. Testes (`tests/`, `unittest`)
Ver TESTS.md. Comando: `python -m unittest discover -s tests`.

### 6. Documentação
Atualizar `CLAUDE.md` (novo módulo, contrato `analysis`, comando de testes, nota desatualizada sobre o Dockerfile) e
`README.md` (como rodar os testes).

## Riscos e mitigação
| Risco | Mitigação |
|---|---|
| Refatoração alterar o tamanho calculado | Teste de regressão gravado **antes** de mexer no motor. |
| Trecho errado por desalinhamento de índices após remover acentos | Mapa de posições + teste com texto acentuado. |
| IA inventar trechos | Validação por substring; trecho inválido descartado. |
| Frases repetitivas entre cards | Templates por dimensão e por tamanho; teste garante justificativas distintas. |
| XSS via história/IA | `escapeHtml` em todo texto dinâmico; revisão de código focada nisso. |

## Arquivos afetados
- Novo: `explanation.py`, `tests/test_local_classifier.py`, `tests/test_explanation.py`, `tests/test_api.py`,
  `tests/fixtures.py`.
- Alterado: `local_classifier.py`, `app.py`, `templates/index.html`, `static/app.js`, `static/style.css`, `Dockerfile`,
  `CLAUDE.md`, `README.md`.

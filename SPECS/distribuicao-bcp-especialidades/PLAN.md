# PLAN — Distribuição da Complexidade por Especialidade

## Onde entra na arquitetura atual

```
/api/classificar
  motor (local | IA)  ──► tamanhos por dimensão ──► _score (SCORES)        ← inalterado
        │
        ├─ evidências locais (local_classifier.analyze_locally — sempre roda, determinístico)
        ├─ revisão visual (visual.merge, modo local)   / análise visual (multimodal, modo inteligente)
        ▼
  distribution.collect_responsibilities(engine, review|visual) ─► {dimensão: {resp_id: força, fontes}}
  distribution.distribute(points_by_dimension, responsibilities, catalog) ─► resultado em décimos
  explanation (textos) ─► analysis.distribution
/api/distribuicao/validar  ─► distribution.apply_adjustments(...) ─► resultado validado + registro de ajuste
```

## Módulos

### Novo `distribution/`
- `catalog.py`: `CATALOG_VERSION = "2026.11-1"`, `RESPONSIBILITIES` (id, dimensão, rótulo, peso BE, fundamento),
  `SPECIALTIES` (id, rótulo, camada, plataformas), conjuntos `CLIENT_EVIDENCE`/`SERVER_EVIDENCE`.
- `evidence.py`: `collect(engine, review=None, visual=None)`:
  - grupos de sinal → responsabilidade (`decision→regra.decisao`, `step→regra.fluxo`, `formula→regra.validacao`,
    `exception→regra.excecao`, `alternative_flow→regra.alternativo`, `new_context→ui.tela_nova`,
    `dynamic→ui.dinamico`, `remote→int.remoto`, `ephemeral→int.pontual`, `device→int.dispositivo`);
  - tipos de elemento (`UI_ELEMENT_TYPE_BY_PATTERN` e tipos da revisão) → `ui.campo|acao|lista|mensagem|outro`;
  - sistemas `Mensageria`/`Webhook` → `int.assincrono`;
  - força = máximo entre fontes; guarda as fontes (Texto, Tela N) e o trecho para a memória de cálculo.
- `engine.py`: `distribute(points, responsibilities)` (fórmula RF3, aritmética em décimos inteiros, maior resto),
  `apply_adjustments(calculated, adjustments)` (percentual BE por dimensão → mesmos invariantes). Funções puras.
- `explain.py`: justificativa, principais responsabilidades por especialidade, itens de validação, memória de cálculo
  (critérios, pesos, fórmulas preenchidas com os números da história, regras D3/D4 acionadas, limitações).

### `app.py`
- `_build_result` acrescenta `analysis.distribution` (nos três modos: textual, local_visual, multimodal).
- `POST /api/distribuicao/validar`: recebe `points` por dimensão, `calculated_share` (para registrar o original),
  `adjustments` `{dimensão: be_percent}`, `justification`, `responsible`; valida e devolve o resultado validado e o
  registro `{timestamp UTC, responsável, justificativa, antes, depois, catalog_version}`. Sem persistência.

### Front-end
- `templates/index.html`: nova `<section class="distribution">` abaixo de "Onde está a complexidade?", com cards,
  barra, tabela, justificativa, responsabilidades, `<details>` "Memória de cálculo" e painel "Validar distribuição".
- Novo `static/distribution.js`: render, painel de ajuste (inputs `range` + número, passo 5), chamada ao endpoint,
  calculado × validado, trilha de ajustes, exportação JSON (download local, sem servidor).
- `app.js`: chama o render após cada cálculo; guarda distribuição/ajustes na entrada do histórico.
- `style.css`: reaproveita cards, barra, `details` e variáveis da Roadcard; cores: Back-end `--ink` (marinho),
  Front-end `--brand-bright` (ciano), A definir hachurado neutro.

## Proposta de interface (desktop)

```
┌ Distribuição da complexidade por especialidade ─────────────────── [Validar distribuição] ┐
│ ┌ Total ─────┐ ┌ Back-end ─────┐ ┌ Front-end ────┐                                        │
│ │  9 BCP     │ │ 6,3 BCP  70%  │ │ 2,7 BCP  30%  │      Calculado automaticamente        │
│ └────────────┘ └───────────────┘ └───────────────┘                                        │
│ ███████████████████████████████████▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓  Back-end 70% · Front-end 30%          │
│ A maior parte da complexidade está no Back-end, puxada por Integrações (consulta ao PIX).   │
│                                                                                           │
│ Dimensão                 BCP   Back-end   Front-end   Base                                │
│ Regras de negócio (M)     3      1,9        1,1       decisão, validação, exceção         │
│ Interface (XS)            1      0,1        0,9       mensagem de erro                    │
│ Integrações (L)           5      4,3        0,7       serviço remoto, troca pontual       │
│ Total                     9      6,3        2,7                                           │
│                                                                                           │
│ Back-end: regra condicional, validação, integração PIX…   Front-end: mensagem de erro…    │
│ ⚠ Distribuição da complexidade de negócio — não representa horas de esforço.              │
│ ▸ Memória de cálculo                                                                      │
└───────────────────────────────────────────────────────────────────────────────────────────┘
Após validação: cards com dois valores (Calculado → Validado), selo "Validado pela Engenharia
em 26/11/2026 22:10 por <responsável>", justificativa e "Histórico de ajustes (2)".
```
Mobile: cards empilhados, tabela vira lista por dimensão.

## Riscos e mitigação
| Risco | Mitigação |
|---|---|
| Pesos percebidos como arbitrários | Fundamento por responsabilidade, versão do catálogo no resultado, ajuste manual com trilha, revisão com a Engenharia (D1). |
| Repetição de palavras distorcer | Presença com força, não contagem (D2). |
| Atribuir Front-end a história sem tela (e vice-versa) | Regra da camada ausente com aviso (D3). |
| XS mínimo sem evidência gerar ruído | Inferência proporcional sinalizada; "a definir" só sem evidência alguma (D4). |
| Arredondamento quebrar a soma | Décimos inteiros; F = P − B por dimensão; maior resto nos percentuais; testes de propriedade. |
| Confusão com esforço | Aviso fixo; sem horas nesta etapa; registro de especialidades separado de plataformas. |
| Regressão do BCP | A distribuição só lê tamanhos; baseline e todos os testes atuais continuam. |

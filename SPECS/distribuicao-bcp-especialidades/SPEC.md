# SPEC — Distribuição da Complexidade por Especialidade

## 1. Problema
O BCP mede a complexidade de negócio da história em três dimensões, mas não mostra **onde** essa complexidade se
materializa tecnicamente. Gestores e times precisam saber, no refinamento e no planejamento, quanto da complexidade
recai sobre Back-end e quanto sobre Front-end.

## 2. Objetivo
Distribuir os **mesmos** pontos BCP da história entre Back-end e Front-end, de forma determinística, rastreável e
fundamentada em evidências, sem alterar a matriz BCP e sem confundir complexidade com esforço (horas).

## 3. Princípios (invariantes)
1. Matriz inalterada: XS=1, S=2, M=3, L=5, XL=8. Tamanhos e total vêm do cálculo atual.
2. Conservação: `BCP Back-end + BCP Front-end + BCP a definir = BCP total` (exato, em décimos).
3. Sem dupla contagem: cada responsabilidade conta uma vez por dimensão, mesmo que apareça no texto e nas imagens.
4. Sem invenção: só responsabilidades com evidência; o que não tem evidência vai para "a definir" ou é inferido de
   forma explícita (D4) e sinalizado para validação.
5. Determinismo: mesmas evidências → mesmo resultado (catálogo versionado, sem IA no cálculo).
6. Complexidade ≠ esforço: a seção avisa que não representa horas.

## 4. Requisitos funcionais

### RF1 — Responsabilidades (catálogo versionado)
Cada evidência encontrada vira uma **responsabilidade** de um catálogo fixo. Cada responsabilidade pertence a uma
dimensão e tem um peso Back-end `w` (Front-end = `1 − w`), com justificativa documentada.

| Id | Dimensão | Responsabilidade | w Back-end | w Front-end | Fundamento |
|---|---|---|---:|---:|---|
| `regra.decisao` | Regras | Decisão condicional / regra de negócio | 0,75 | 0,25 | Regra garantida no servidor; a tela reflete o estado (habilita, oculta, avisa). |
| `regra.fluxo` | Regras | Fluxo com etapas / aprovação | 0,60 | 0,40 | Estado do processo persistido no servidor; jornada por etapas na tela. |
| `regra.validacao` | Regras | Cálculo ou validação | 0,50 | 0,50 | Validação existe nos dois lados: segurança no servidor, retorno imediato na tela. |
| `regra.excecao` | Regras | Tratamento de erro/exceção | 0,60 | 0,40 | Erro tratado no servidor; mensagem e estado de erro na tela. |
| `regra.alternativo` | Regras | Fluxo alternativo | 0,50 | 0,50 | Desvio decidido no servidor e conduzido na jornada. |
| `ui.campo` | Interface | Campos de entrada (campo, seleção, checkbox, upload) | 0,20 | 0,80 | Componente na tela; dado recebido e persistido pelo servidor. |
| `ui.acao` | Interface | Botões e ações | 0,10 | 0,90 | Ação na tela; dispara operação no servidor. |
| `ui.lista` | Interface | Listas, tabelas e cards | 0,35 | 0,65 | Exibição na tela; consulta, filtro e paginação no servidor. |
| `ui.mensagem` | Interface | Mensagens de erro/sucesso | 0,10 | 0,90 | Exibição na tela; conteúdo pode vir do servidor. |
| `ui.tela_nova` | Interface | Tela ou contexto novo | 0,15 | 0,85 | Rota e composição na tela; carga de dados no servidor. |
| `ui.dinamico` | Interface | Comportamento dinâmico | 0,25 | 0,75 | Interação na tela; tempo real pode exigir push/consulta no servidor. |
| `ui.outro` | Interface | Outros componentes (gráfico, menu, aba, modal) | 0,15 | 0,85 | Predominantemente visual. |
| `int.remoto` | Integrações | Serviço remoto / sistema externo | 0,90 | 0,10 | Chamada feita pelo servidor; a tela exibe estados de carregamento. |
| `int.pontual` | Integrações | Troca pontual (consulta, transação, pagamento) | 0,80 | 0,20 | Resposta síncrona; estados de espera e erro na tela. |
| `int.assincrono` | Integrações | Mensageria / webhook | 1,00 | 0,00 | Processamento assíncrono exclusivamente no servidor. |
| `int.dispositivo` | Integrações | Dispositivo físico | 0,30 | 0,70 | Acesso ao recurso a partir do cliente. |

Esses pesos são a **calibração inicial** proposta (D1). Ficam num único arquivo versionado (`catalog_version`), e todo
resultado registra a versão usada.

### RF2 — Origem das evidências
- **Texto:** sinais do `local_classifier` (já existentes) → responsabilidades (tabela de mapeamento no PLAN).
- **Imagens (modo local):** elementos confirmados na revisão → `ui.*` por tipo; tela "nova" → `ui.tela_nova`;
  marcado dinâmico → `ui.dinamico`; indício de campo obrigatório → `regra.validacao` como indício.
- **Imagens (modo inteligente):** elementos `in_scope` da análise visual → tipo por vocabulário do nome.
- **Força:** `fato` = 1,0; `indício` = 0,5; confirmado pelo usuário = 1,0. Presença, não contagem (D2).
- Em qualquer modo, a distribuição usa o extrator **local e determinístico** (D7); a IA nunca decide percentuais.

### RF3 — Fórmula
Para cada dimensão `d` com pontos `P_d` (do cálculo BCP) e responsabilidades `R_d` com força `s_r`:

```
W_d        = Σ s_r                                  (r ∈ R_d)
share_BE_d = Σ s_r · w'_r / W_d                     (se W_d > 0)
B_d        = arred(10 · P_d · share_BE_d) / 10      (meio para cima, passo de 0,1 BCP)
F_d        = P_d − B_d
U_d        = 0
```
`w'_r` é o peso do catálogo, exceto pela **regra da camada ausente** (D3):
- sem nenhuma evidência de cliente na história (`ui.*` ou `int.dispositivo`) → `w'_r = 1` (tudo Back-end);
- sem nenhuma evidência de servidor (`regra.decisao`, `regra.fluxo`, `regra.excecao`, `int.*` exceto dispositivo) →
  `w'_r = 0` (tudo Front-end).
- Em ambos os casos, gera item de validação humana (ex.: "Nenhuma evidência de servidor: confirme se 'salvar' grava
  dados").

**Dimensão sem evidência** (`W_d = 0`, típico do XS mínimo da matriz) (D4):
- se outras dimensões têm evidência → `share_BE_d = Σ_{e} P_e·share_BE_e / Σ_{e} P_e` (proporção ponderada das
  dimensões com evidência), marcada **inferência**;
- se nenhuma dimensão tem evidência → `U_d = P_d` ("a definir") e validação humana obrigatória.

**Totais:** `B = Σ B_d`, `F = Σ F_d`, `U = Σ U_d`, com `B + F + U = T` exato (aritmética em décimos inteiros).
**Percentuais:** `B/T`, `F/T`, `U/T` arredondados pelo maior resto para somar 100.

### RF4 — Exemplos (calculados pelo protótipo com o extrator atual)
| História | Total | Back-end | Front-end | A definir |
|---|---:|---:|---:|---:|
| Checkout com PIX (fullstack) | 9 | 6,3 (70%) | 2,7 (30%) | 0 |
| Aprovação de crédito (fullstack) | 18 | 10,7 (59%) | 7,3 (41%) | 0 |
| Sincronizar catálogo com o ERP via API + fila (só back-end) | 7 | 7,0 (100%) | 0 | 0 |
| Incluir campos e botão em tela existente (só front-end) | 3 | 0 | 3,0 (100%) | 0 |
| Alterar texto do rodapé (sem evidência) | 3 | 0 | 0 | 3,0 (100%) |

Detalhe do checkout com PIX:
| Dimensão | BCP | Responsabilidades (força) | share BE | Back-end | Front-end |
|---|---:|---|---:|---:|---:|
| Regras (M) | 3 | decisão (1), validação (1), exceção (1) | (0,75+0,50+0,60)/3 = 0,6167 | 1,9 | 1,1 |
| Interface (XS) | 1 | mensagem (1) | 0,10 | 0,1 | 0,9 |
| Integrações (L) | 5 | remoto (1), pontual (0,5) | (0,90+0,5·0,80)/1,5 = 0,8667 | 4,3 | 0,7 |
| **Total** | **9** | | | **6,3** | **2,7** |

### RF5 — Interface (abaixo do resultado principal)
- Cards: BCP total, Back-end (pontos + %), Front-end (pontos + %) e, se houver, "A definir".
- Barra horizontal Back-end / Front-end / A definir.
- Tabela por dimensão: BCP, Back-end, Front-end, A definir, base (evidência ou inferência).
- Justificativa (1–2 frases geradas por template) e principais responsabilidades por especialidade.
- Aviso: "Distribuição da complexidade de negócio, não de esforço em horas."
- `<details>` "Memória de cálculo": versão do catálogo, critérios, evidências por responsabilidade (com fonte Texto /
  Tela N), pesos aplicados, fórmulas com os números da história, regras D3/D4 acionadas, limitações.

### RF6 — Validação pela Engenharia
- Botão "Validar distribuição" abre, por dimensão, o percentual Back-end (0–100%, passo 5%); Front-end = restante.
- Justificativa obrigatória (mínimo de 15 caracteres) e nome do responsável (opcional).
- Recalcula no servidor (`POST /api/distribuicao/validar`) com a mesma aritmética: o total nunca muda.
- Resultado mostra lado a lado **Calculado automaticamente** × **Validado pela Engenharia**, com selo, data/hora,
  responsável e justificativa. Ajustes sucessivos ficam numa trilha (histórico de ajustes).
- Rastreabilidade: a trilha fica na entrada do histórico da sessão e pode ser exportada (JSON) (D6).

### RF7 — Preparação para evolução
- Especialidades num registro (`SPECIALTIES`) com `id`, rótulo e `camada` (`servidor` | `cliente`). Hoje:
  `backend` (servidor) e `frontend` (cliente, plataformas `["web"]`).
- Android/iOS/Web serão **plataformas da camada cliente**: compartilham os mesmos BCP de cliente, sem duplicar; o
  esforço por plataforma será calculado depois (horas/BCP por plataforma).
- QA e DevOps são transversais e de esforço: ficam fora da distribuição de complexidade; o registro já prevê o campo.
- O resultado expõe `distribution.specialties[]` (lista), não campos fixos, para acomodar novas especialidades.
- Nada de horas, Jira, capacidade ou Sprints nesta etapa.

## 5. Não funcionais
- Sem dependências novas; sem IA no cálculo; mesmo resultado em Windows e Docker.
- Cálculo em microssegundos (aritmética sobre sinais já extraídos).
- Textos em português, identidade visual Roadcard, responsivo, acessível (barra com `aria-label`, tabela com cabeçalhos).
- Entradas da validação sanitizadas (percentuais inteiros 0–100 múltiplos de 5, textos limitados e escapados).

## 6. Critérios de aceite
1. Tamanhos e total BCP idênticos ao cálculo atual (baseline).
2. `B + F + U = T` em todos os cenários e após ajustes.
3. Percentuais somam 100 quando `U = 0`; com `U > 0` também somam 100 contando "a definir".
4. Cenários só back-end, só front-end e fullstack produzem distribuições coerentes (exemplos RF4).
5. Imagens confirmadas mudam responsabilidades de Interface sem dupla contagem com o texto.
6. Sem imagens o cálculo funciona.
7. Falta de evidência gera "a definir" ou inferência sinalizada + validação humana.
8. Usuário ajusta, justifica e vê calculado × validado com trilha.
9. Mesma entrada → mesmo resultado (teste de determinismo).
10. Testes existentes passam; novos testes cobrem fórmulas, arredondamentos e cenários.

## 7. Limitações conhecidas
- Os pesos do catálogo são uma calibração inicial fundamentada, não uma medição: precisam ser revisados com a Engenharia
  e versionados. O ajuste manual existe para corrigir casos concretos.
- A qualidade depende das evidências: o extrator local reconhece vocabulário, não entende arquitetura. Ex.: "salvar"
  sem menção a gravação não vira evidência de servidor.
- No modo inteligente, os tamanhos vêm da IA, mas a distribuição usa o extrator local; se a IA vir complexidade que o
  extrator não encontra, a dimensão cai na inferência ou em "a definir" e é sinalizada.
- Sem banco de dados, a trilha de validação vive na sessão do navegador (exportável), não num registro permanente.

## 8. Decisões para aprovação
- **D1** Catálogo e pesos da tabela RF1 como calibração inicial versionada.
- **D2** Presença com força (fato 1,0 / indício 0,5), não contagem de ocorrências (evita que repetir palavras distorça).
- **D3** Regra da camada ausente (zera a especialidade sem nenhuma evidência na história, com aviso).
- **D4** Dimensão sem evidência inferida pela proporção das dimensões com evidência (sinalizada); "a definir" só
  quando nada tem evidência. *Alternativa:* sempre "a definir".
- **D5** Precisão de 0,1 BCP. *Alternativa:* inteiros (distorce dimensões de 1–3 BCP).
- **D6** Validação na sessão do navegador + exportação JSON (sem persistência no servidor nesta etapa).
- **D7** Distribuição sempre pelo extrator local determinístico, também no modo inteligente.

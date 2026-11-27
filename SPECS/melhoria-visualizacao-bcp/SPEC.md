# SPEC — Melhoria da visualização do resultado BCP

## 1. Problema

A seção "Onde está a complexidade?" mostra, em cada card, uma justificativa gerada pelo classificador local no formato
"Encontrado: 9 indício(s) de ponto de decisão (“caso”, “quando”, “se o”…)". Isso:

- expõe contagens de ocorrências de termos como se fossem quantidades de regras;
- repete a tabela de pontuação (XS = 1 · S = 2 …) em todos os cards;
- não diz qual dimensão concentra a complexidade nem a proporção entre elas;
- não diferencia o que foi lido na história (fato) do que foi deduzido (indício/inferência).

O total e o detalhamento ficam num painel lateral ("Resultado atual") separado dos cards.

## 2. Objetivo

Qualquer usuário deve entender, em leitura rápida: o total, onde a complexidade se concentra, por que cada dimensão
recebeu seu tamanho, quais trechos da história sustentam isso e qual critério BCP foi aplicado. Detalhes técnicos
ficam disponíveis, mas recolhidos.

## 3. Escopo

### Dentro
- Novo bloco **Resumo executivo** no início da seção.
- Reestruturação dos **3 cards** de dimensão.
- Justificativas e fatores em **linguagem natural**, ancorados em trechos da história.
- Seção expansível **Detalhes da análise**.
- Testes automatizados (não há testes hoje).

### Fora
- Alterar pesos (XS=1, S=2, M=3, L=5, XL=8), limiares ou padrões que decidem o tamanho.
- Alterar `/api/calculate`, histórico da sessão, limite de 10.000 palavras, campo de descrição.
- Persistência, autenticação, novos endpoints.

## 4. Requisitos funcionais

### RF1 — Resumo executivo (topo da seção)
| Item | Regra |
|---|---|
| Total | `total` em BCP, idêntico ao cálculo atual. |
| Dimensão principal | A de maior pontuação. Empate entre duas → cita as duas. Três iguais → "complexidade distribuída igualmente". |
| Distribuição % | `valor / total`, arredondada por maior resto para somar exatamente 100%. |
| Barra horizontal | Barra empilhada com 3 segmentos proporcionais, cor por dimensão, legenda textual com nome e %. |
| Resumo | 1–2 frases geradas por template, sem inventar dados (ver §6). |

### RF2 — Card de dimensão
Ordem fixa: nome · tamanho (XS–XL) · pontos BCP · nível em linguagem natural · justificativa (1 frase) ·
principais fatores (até 4) · critério da matriz BCP correspondente ao tamanho.

Nomenclatura: XS complexidade mínima · S baixa · M moderada · L alta · XL muito alta.

A tabela de pontos **não** aparece nos cards (já está no cabeçalho da página).

### RF3 — Justificativas e fatores
Cada fator tem: `descricao` (linguagem de negócio), `tipo` (`fato` | `indicio` | `inferencia`), `trecho` (opcional,
literal da história).

Categorias de fator identificadas quando houver evidência:
regras/validações · decisões condicionais · fluxos alternativos · alterações de interface · integrações entre sistemas ·
dependências externas · tratamento de exceções.

- **Fato**: termo explícito e inequívoco presente na história (ex.: "integrar com o SAP", "nova tela", "impressora").
- **Indício**: termo que sugere, mas não garante, o fator (ex.: "quando", "status", "processo").
- **Inferência**: conclusão derivada da ausência ou combinação de sinais (ex.: "sem menção a nova tela, presume-se tela
  existente").

Sem evidência na dimensão → mensagem explícita: "A história não traz informações sobre … Classificada no nível mínimo por
falta de evidência." Nenhuma contagem de termos aparece na visão principal.

### RF4 — Detalhes da análise (expansível, recolhido por padrão)
Por dimensão: motor usado (local ou IA), palavras-chave encontradas, indicadores e limiares aplicados (ex.: "pontos de
decisão ≥ 3 → L"), critério da matriz, evidências (trechos) e justificativa técnica. Para o motor IA, mostra a
justificativa original e os fatores retornados; não há palavras-chave.

### RF5 — Estado inicial e erros
Antes do primeiro cálculo: cards mostram só nome e descrição; resumo e detalhes ocultos. Erros continuam na área de status
existente.

## 5. Requisitos não funcionais
- Português do Brasil, frases curtas.
- Identidade visual atual (paleta `--ink`, `--green`, `--lime`, `--orange`, fontes). Uma cor discreta por dimensão.
- Responsivo: cards empilham abaixo de 800px; barra e legenda legíveis em 360px.
- Acessível: `<details>/<summary>` nativo; barra com `role="img"` e `aria-label` com as porcentagens; legenda em texto
  (não depende de cor); resultado em região `aria-live`; contraste AA.
- Segurança: todo texto vindo da história ou da IA é escapado antes de ir ao HTML.
- Sem novas dependências (testes com `unittest` da biblioteca padrão).

## 6. Contrato de resposta (`POST /api/classificar`)

Campos atuais mantidos (`sizes`, `values`, `total`, `justifications`, `criteria`, `source`). Novo campo `analysis`:

```json
{
  "analysis": {
    "summary": {
      "total": 10,
      "main_dimensions": ["boundaries"],
      "distribution": {"business_rules": 30, "interface_elements": 20, "boundaries": 50},
      "text": "A maior parte da complexidade está em Integrações e fronteiras (50%), classificada como L — complexidade alta."
    },
    "dimensions": {
      "business_rules": {
        "label": "Regras de negócio",
        "size": "M", "points": 3, "level": "complexidade moderada",
        "justification": "Há um processo com ao menos uma decisão condicional.",
        "factors": [{"descricao": "Decisão condicional", "tipo": "fato", "trecho": "Se o cupom estiver vencido, exibir mensagem de erro"}],
        "criterion": "processo iterativo com poucas fases/etapas e poucos pontos de decisão",
        "no_evidence": false,
        "technical": {
          "engine": "local",
          "engine_label": "Motor local por regras e palavras-chave",
          "keywords": ["se o", "validacao"],
          "indicators": [{"key": "decision", "name": "Sinais de decisão", "value": 1}],
          "rule": "sinais de decisão entre 1 e 2 → M",
          "evidence": ["Se o cupom estiver vencido, exibir mensagem de erro"],
          "justification": "Encontrado: 1 indício(s) de ponto de decisão (“se o”)…"
        }
      }
    }
  }
}
```

## 7. Critérios de aceite
1. `total` e `sizes` idênticos aos atuais para o conjunto de histórias de referência (teste de regressão).
2. Cada dimensão tem justificativa própria; nenhuma justificativa da visão principal contém contagem de termos.
3. Dimensão principal e distribuição (soma 100%) exibidas no topo.
4. Todo `trecho` é substring literal da história analisada.
5. Dimensão sem evidência exibe a mensagem de ausência.
6. "Detalhes da análise" existe, começa recolhido e contém palavras-chave, indicadores, critério, evidências e
   justificativa técnica.
7. Layout funcional em 1280px e 375px.
8. `python -m unittest` passa.

## 8. Decisões que precisam de aprovação
- **D1 — Painel lateral "Resultado atual"**: proposta é **substituí-lo pelo Resumo executivo** no topo da seção (evita
  mostrar o total duas vezes). Alternativa: manter o painel e adicionar o resumo.
- **D2 — Prompt da IA**: proposta é pedir também `fatores` (descrição, tipo, trecho) no JSON. Não muda a regra de
  classificação; o validador aceita resposta sem fatores e descarta trechos que não existam literalmente na história.
- **D3 — Novos padrões só descritivos**: para "tratamento de exceções" e "fluxos alternativos" serão adicionados padrões
  (ex.: "erro", "falha", "caso contrário") usados **apenas** para listar fatores, sem efeito no tamanho.

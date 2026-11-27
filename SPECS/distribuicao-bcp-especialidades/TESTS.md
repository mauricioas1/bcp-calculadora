# TESTS — Distribuição da Complexidade por Especialidade

`unittest`, sem dependências novas. O motor é testado com funções puras (sem servidor) e via API.

## 1. Invariantes (propriedades)
| ID | Caso | Esperado |
|---|---|---|
| I1 | Todas as combinações de tamanhos (5³) × conjuntos de responsabilidades gerados | `B + F + U = T` exato (décimos). |
| I2 | Idem | Percentuais inteiros somam 100. |
| I3 | Idem | `0 ≤ B_d, F_d, U_d ≤ P_d`. |
| I4 | Mesma entrada 2× | Resultado idêntico (determinismo). |
| I5 | 8 histórias de referência | Tamanhos e total iguais ao `BASELINE` (cálculo BCP intocado). |

## 2. Fórmula e arredondamento
| ID | Caso | Esperado |
|---|---|---|
| F1 | Regras M com decisão, validação, exceção (fato) | share 0,6167 → BE 1,9 / FE 1,1. |
| F2 | Integrações L com remoto (1) e pontual (0,5) | share 0,8667 → BE 4,3 / FE 0,7. |
| F3 | Meio exato (ex.: P=1, share 0,25 → 0,25) | Arredonda 0,3 (meio para cima) e FE = 0,7. |
| F4 | Percentuais 1/3 | 34/33/33 (maior resto). |
| F5 | Indício (0,5) vs fato (1,0) | Peso proporcional à força. |
| F6 | Responsabilidade repetida no texto e na imagem | Conta uma vez (força = máximo). |

## 3. Cenários
| ID | Caso | Esperado |
|---|---|---|
| C1 | Checkout PIX | 9 = 6,3 + 2,7 (70/30). |
| C2 | Aprovação de crédito | 18 = 10,7 + 7,3 (59/41). |
| C3 | Só back-end (ERP + API + fila) | 100% Back-end; aviso "nenhuma evidência de cliente". |
| C4 | Só front-end (campos + botão em tela existente) | 100% Front-end; aviso "nenhuma evidência de servidor". |
| C5 | Sem evidência (rodapé) | 100% a definir; validação humana obrigatória. |
| C6 | Dimensão XS sem evidência numa história mista | Inferida pela proporção; marcada "inferência". |
| C7 | Modo local com revisão: tabela confirmada só na imagem | `ui.lista` presente com fonte "Tela N". |
| C8 | Modo local: tela marcada "contexto" | Seus elementos não geram responsabilidades. |
| C9 | Modo inteligente simulado | Distribuição calculada pelo extrator local; elementos visuais mapeados por vocabulário. |

## 4. Validação (ajustes)
| ID | Caso | Esperado |
|---|---|---|
| V1 | Ajustar Regras para 40% BE | B_regras = arred(0,4·P), total preservado, calculado × validado presentes. |
| V2 | Ajustar dimensão "a definir" | U vira 0 nessa dimensão. |
| V3 | Percentual fora de 0–100, não múltiplo de 5, não inteiro | 400. |
| V4 | Justificativa ausente ou < 15 caracteres | 400. |
| V5 | Pontos inconsistentes com a matriz (ex.: 4) | 400. |
| V6 | Registro de ajuste | timestamp UTC, responsável (opcional), justificativa, antes/depois, `catalog_version`. |
| V7 | HTML na justificativa | Devolvido como texto (escape no front). |

## 5. API e página
| ID | Caso | Esperado |
|---|---|---|
| A1 | `/api/classificar` nos 3 modos | `analysis.distribution` com especialidades, dimensões, memória, versão. |
| A2 | Campos legados | Inalterados. |
| A3 | Página | Seção "Distribuição da complexidade por especialidade", `<details>` "Memória de cálculo", botão "Validar distribuição". |

## 6. Navegador (headless) e manual
- [ ] B1 Cenários C1, C3, C4 e C5 renderizados em 1280 e 375 px, sem rolagem horizontal.
- [ ] B2 Ajuste com justificativa → calculado × validado e trilha.
- [ ] B3 Exportar JSON baixa o arquivo com a memória e os ajustes.
- [ ] H1 Revisão dos pesos do catálogo com a Engenharia (pessoa).
- [ ] H2 Teclado/leitor de tela no painel de validação (pessoa).

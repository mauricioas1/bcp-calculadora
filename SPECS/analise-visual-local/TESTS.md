# TESTS — Análise visual local

`unittest`. Imagens geradas em memória com Pillow (com gabarito). Testes que dependem de OCR/OpenCV são pulados com
aviso (`skipUnless(visual.available())`) se as dependências não estiverem instaladas.

## 1. Regressão
| ID | Caso | Esperado |
|---|---|---|
| G1 | 74 testes atuais | Passam (ajuste só onde o contrato muda por D3: modo padrão local). |
| G2 | Texto puro, modo local | Tamanhos iguais ao `BASELINE`. |
| G3 | Texto puro, modo inteligente | Corpo do Gemini idêntico ao atual. |

## 2. Pré-processamento e segurança
| ID | Caso | Esperado |
|---|---|---|
| P1 | PNG/JPEG/WEBP válidos | Decodificados para matriz BGR ≤ 1600 px. |
| P2 | Imagem acima do limite de pixels | Recusada como limitação, sem decodificar inteira. |
| P3 | Assinatura válida, conteúdo corrompido | Limitação "não foi possível ler a imagem"; demais telas seguem. |
| P4 | Rede bloqueada (`socket.socket.connect` lança erro) | `visual.analyze` conclui normalmente. |
| P5 | Logs | Sem texto extraído, rótulos, nomes de arquivo ou bytes. |
| P6 | Disco | Nenhum arquivo criado no diretório temporário durante a análise. |

## 3. Detecção e OCR (telas sintéticas)
| ID | Caso | Esperado (piso, não teto) |
|---|---|---|
| D1 | Formulário com 4 campos com borda | ≥ 3 campos detectados, rótulos via OCR. |
| D2 | Botão preenchido "Enviar proposta" | Detectado como botão com o texto. |
| D3 | Tabela 5×5 com grade | Uma tabela com linhas/colunas aproximadas. |
| D4 | Rótulo com `*` | Indício "possível campo obrigatório". |
| D5 | Texto "Consultar Serasa" na imagem | Indício para validação, **não** integração. |
| D6 | Painel com borda e divisória | **Não** classificado como tabela. |
| D7 | Título com letras "B", "P" | **Não** gera caixas de seleção. |
| D8 | OCR em tela sintética | ≥ 90% das palavras. |

## 4. Combinação e revisão (RF4)
| ID | Caso | Esperado |
|---|---|---|
| R1 | Texto cita "tabela"; imagem confirma 1 tabela | Conta 1. |
| R2 | Texto cita "campos" (1 menção); imagem confirma 6 campos | Conta 6 → interface ≥ L pela regra atual (> 5). |
| R3 | Mesmo campo "CPF" em Tela 1 e Tela 2 | Conta 1. |
| R4 | Tela marcada "apenas contexto" | Seus elementos não contam. |
| R5 | Elemento ignorado | Não conta. |
| R6 | Nenhum elemento marcado dinâmico | Sinais dinâmicos só do texto. |
| R7 | Tela "nova" confirmada | Novo contexto = sim. |
| R8 | Imagens com indícios de regra/integração | Tamanhos de Regras e Integrações iguais ao texto puro. |
| R9 | `visual_review` inválido (tipos fora do domínio, > 60 elementos, strings longas) | 400 ou normalizado; nunca erro 500. |

## 5. API
| ID | Caso | Esperado |
|---|---|---|
| A1 | `/api/imagens/analisar` sem chave | 200 com telas, textos, elementos, limitações. |
| A2 | `/api/classificar` modo local + revisão | 200, `mode = local_visual`, fatores com "Tela N". |
| A3 | Modo inteligente sem chave | 400/503 explicando; modo local continua disponível. |
| A4 | `/api/options` | `ai_available`, `default_mode`, `visual_local_available`. |
| A5 | Dependências ausentes (simulado) | `/api/imagens/analisar` responde 503 explicando; texto continua funcionando. |

## 6. Navegador (headless) e manual
- [ ] B1 Anexar 3 telas sintéticas, calcular no modo local → painel de revisão com elementos.
- [ ] B2 Ignorar, mudar tipo, adicionar elemento, marcar tela como contexto → resultado coerente.
- [ ] B3 Resultado com limitações e evidências; 1280 e 375 px sem rolagem horizontal.
- [ ] H1 Teclado e leitor de tela no painel de revisão (pessoa).
- [ ] H2 Telas reais do time (pessoa): medir quantas correções foram necessárias por tela.
- [ ] H3 `docker compose up --build` em máquina com Docker.

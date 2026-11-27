# Prova de conceito — análise visual local

Data: 26/11/2026. Máquina: Windows 11, Python 3.12.10, CPU (sem GPU).
Script: `SPECS/analise-visual-local/poc/poc.py` (gera as telas sintéticas, roda detecção + OCR e mede).

## O que foi testado
| Peça | Biblioteca | Versão |
|---|---|---|
| Detecção de componentes | OpenCV (`opencv-python-headless`) | 5.1.0.95 |
| OCR | RapidOCR (modelos PP-OCRv6 do PaddleOCR em ONNX) + `onnxruntime` | 3.10.0 / 1.32.0 |
| Geração/preparo de imagens | Pillow | 13.0.0 |

**Tesseract não foi medido**: não está instalado e, no Windows, exige um instalador à parte (fora do `pip`) e o pacote de idioma `por`. A avaliação dele abaixo é por documentação, não por medição.
**PaddleOCR completo não foi instalado**: o RapidOCR usa os mesmos modelos do PaddleOCR, sem o framework `paddlepaddle`.

## Conjuntos
- **Sintético (6 telas, gabarito exato):** formulário com campos/obrigatórios/checkbox/botões; tela com pesquisa e tabela 5×5; lista de 4 cards; modal sobre fundo escurecido; formulário estilo Material (campos só com linha inferior, botão só texto); o formulário reduzido para 960 px em JPEG qualidade 55.
- **Real (3 capturas da própria Calculadora BCP):** interface rica, tema escuro, chips, barras, seções recolhíveis. **Não** usadas para ajustar as regras.

## Resultados

### OCR
| Conjunto | Palavras reconhecidas | Tempo por imagem |
|---|---|---|
| Sintético (1280×800 e 960×600) | 95–100% | 0,7–1,3 s |
| Real (1280×1100 a 1280×3600) | qualitativamente bom, acentos preservados | 2,7–5,8 s |

Erro observado: textos curtos de 1–3 caracteres (ex.: "CPF \*" lido como "Cd\*").

### Detecção de componentes — telas sintéticas (após 1 rodada de ajuste)
| Tipo | Gabarito | Detectados | Acertos | Precisão | Recall |
|---|---|---|---|---|---|
| Campo | 14 | 14 | 14 | 1,00 | 1,00 |
| Botão | 10 | 10 | 9 | 0,90 | 0,90 |
| Checkbox | 2 | 1 | 1 | 1,00 | 0,50 |
| Tabela | 1 | 1 | 1 | 1,00 | 1,00 |
| Card | 4 | 4 | 4 | 1,00 | 1,00 |
| Lista | 1 | 1 | 1 | 1,00 | 1,00 |
| Modal | 1 | 1 | 1 | 1,00 | 1,00 |

Rótulo do campo associado corretamente: 13 de 14. Asterisco de obrigatório: 5 de 6.

⚠️ **Viés:** as regras foram ajustadas olhando essas mesmas telas (antes do ajuste: campos 0,64 de recall, checkbox e modal 0). Os números acima são um teto otimista, não uma estimativa de produção.

### Detecção de componentes — capturas reais (não usadas no ajuste), conferência manual
| Tipo | Detectados | Corretos | Observação |
|---|---|---|---|
| Botão | 7 | 3 | Acertou "Calcular BCP"; errou contador "3 de 6" e segmento de barra. |
| Campo | 6 | 0 | Chips e barras de `<details>` lidos como campo. A área de texto principal foi lida como contêiner. |
| Não detectados | — | — | Links de texto (Ampliar, Remover), área de upload tracejada, cards lado a lado. |

## Conclusões
1. **OCR local é confiável** para texto de interface com fonte ≥ 12 px: é a evidência mais forte que o modo local consegue produzir.
2. **Detecção geométrica funciona em wireframes e formulários simples** (bordas visíveis, botões preenchidos, tabelas com grade) e **falha em interfaces ricas** (temas escuros, chips, componentes sem borda). Precisão real estimada abaixo de 50% para campos e botões nesse tipo de tela.
3. Portanto, o modo local **não pode classificar sozinho a partir das imagens**: os elementos precisam passar pela **revisão do usuário** antes de pesar no cálculo. Isso confirma o requisito de revisão como peça central, não opcional.
4. Comportamentos dinâmicos não são detectáveis em imagens estáticas; o modo local não deve inferi-los.
5. Custo: cerca de 300 MB de dependências; 1–6 s por imagem em CPU (até ~30 s para 6 capturas longas).
6. Os modelos de OCR vêm dentro do pacote (sem download na execução), o que permite operar sem rede.

## Alternativas consideradas
| Opção | Instalação Windows | Docker | Qualidade em telas | Tamanho | Decisão |
|---|---|---|---|---|---|
| **RapidOCR + onnxruntime** | `pip` puro (medido) | `pip` puro | Boa (medido) | ~90 MB + OpenCV | **Recomendado** |
| Tesseract + pytesseract | Instalador externo + idioma `por` + PATH | `apt install tesseract-ocr tesseract-ocr-por` | Média em capturas sem pré-processamento (documentação) | ~60 MB sistema | Alternativa leve, não medida |
| PaddleOCR (paddlepaddle) | Pesado; compatibilidade irregular no Windows | Imagem muito maior | Igual ao RapidOCR (mesmos modelos) | > 500 MB | Descartado |
| OpenCV | `pip` (`headless`, sem GUI) | idem | — | ~126 MB | Necessário (já é dependência do RapidOCR) |
| Pillow | `pip` | idem | — | ~16 MB | Validação, limite de pixels e redução de imagens |

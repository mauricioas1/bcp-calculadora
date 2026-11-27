# SPEC — Análise visual local (sem dependência de API de IA)

## 1. Problema
Hoje, anexar imagens obriga a usar o Gemini: sem `GEMINI_API_KEY` o servidor responde 503 e as imagens não são analisadas.
Isso impede o uso em ambientes sem chave, sem internet ou que não podem enviar telas a terceiros.

## 2. Objetivo
Analisar até 6 imagens **localmente** (sem rede), extrair textos e possíveis componentes, deixar o usuário **revisar e
corrigir** o que foi encontrado e usar apenas o que ele confirmou para complementar a classificação BCP, sem mudar a matriz.

## 3. Resultado da prova de conceito (resumo — detalhes em `POC.md`)
- OCR local (RapidOCR) reconhece 95–100% das palavras em telas limpas, com acentos; 1–6 s por imagem em CPU.
- Detecção geométrica (OpenCV) acerta bem em wireframes e formulários simples, mas em interfaces ricas a precisão real
  ficou abaixo de 50% para campos e botões.
- Conclusão: o modo local **sugere** elementos; **o usuário confirma**. Nada detectado automaticamente pesa no cálculo
  sem revisão.

## 4. Modos de processamento
| Modo | Padrão | Texto | Imagens | Rede |
|---|---|---|---|---|
| **Local** | **Sim** | `local_classifier` | OpenCV + RapidOCR, com revisão do usuário | Nenhuma |
| **Inteligente** | Não (opcional) | Gemini | Gemini multimodal (fluxo atual, uma etapa) | Google Gemini |

- O modo é escolhido na tela. "Inteligente" só fica disponível quando o servidor tem `GEMINI_API_KEY` (`/api/options`
  informa `ai_available`).
- Variável `BCP_DEFAULT_MODE` (`local` | `inteligente`, padrão `local`) define o modo inicial.
- Ausência de chave **não** impede upload nem análise local.

## 5. Requisitos funcionais

### RF1 — Upload
Mantém: até 6 imagens, PNG/JPG/WEBP, 5 MB cada, mesmas ações (ampliar, substituir, remover, remover todas).

### RF2 — Análise local das imagens (etapa 1)
Ao calcular com imagens no modo local, o sistema primeiro **analisa as imagens** e abre a revisão. Por imagem:
- **Textos extraídos** (OCR), com confiança.
- **Elementos sugeridos**, cada um com: tipo (campo, botão, caixa de seleção, tabela, lista, card, modal, mensagem,
  título), rótulo (texto associado), origem (`geometria`, `texto` ou ambos), confiança (`alta`, `media`, `baixa`) e
  indícios (ex.: "asterisco ao lado do rótulo").
- Indícios de regra apenas descritivos (ex.: campo com `*` → "possível campo obrigatório"). Não viram regra de negócio
  sem confirmação.
- Menções a sistemas externos no texto da imagem (ex.: "Serasa") → listadas como **indício para validação**, nunca
  como integração confirmada.
- **Nenhum comportamento dinâmico é inferido.**
- **Limitações** por imagem: OCR com baixa confiança, imagem pequena/borrada, nenhum componente detectado, tempo excedido.

### RF3 — Revisão pelo usuário
Painel "Revise os elementos identificados", por tela:
- Classificar a tela: **nova**, **alteração**, **apenas contexto** (padrão: alteração).
- Por elemento: **considerar/ignorar**, **mudar o tipo**, **editar o rótulo**, marcar **dinâmico** (desmarcado por padrão).
- **Adicionar** elemento que não foi detectado.
- Elementos com o mesmo tipo e rótulo em telas diferentes aparecem agrupados ("Tela 1, Tela 3") e contam uma vez.
- Elementos que repetem algo já citado no texto aparecem marcados "já citado na história".
- Botões: **Confirmar e calcular**, **Voltar**.

### RF4 — Cálculo definitivo (etapa 2)
A história e os **elementos confirmados** (JSON, sem reenviar as imagens) vão para o cálculo. Regras:
- **Elementos de interface:** por tipo, conta-se `max(menções no texto, elementos confirmados nas imagens)` — o que
  aparece no texto e na imagem conta uma vez. Telas "apenas contexto" e elementos ignorados não contam.
- Tela "nova" confirmada → equivale a "nova tela/contexto" no critério.
- "Dinâmico" só conta se o usuário marcou.
- **Regras de negócio e Integrações:** imagens não alteram o tamanho; viram fatores descritivos ("Campo obrigatório
  indicado na Tela 1") e itens de validação humana.
- Limiares e pesos da matriz **inalterados** (XS=1, S=2, M=3, L=5, XL=8).

### RF5 — Resultado
- Tipo de análise: "Local — texto e N imagens revisadas" / "Inteligente (IA) — …" / "Somente textual".
- Fatores com fonte "Texto" ou "Tela N" e a marcação "confirmado pelo usuário".
- "Evidências da análise visual" mostra, por tela, o que foi sugerido, o que foi confirmado e o que foi descartado.
- Bloco de **limitações da análise visual** sempre visível no modo local.

## 6. Segurança
- Modo local: **nenhuma chamada de rede**; modelos de OCR já empacotados (sem download em execução). Teste automatizado
  bloqueia sockets durante a análise local.
- Imagens decodificadas em memória (Pillow com limite de pixels contra "bombas de descompressão"); nada gravado em disco
  pelo app; buffers temporários do Werkzeug descartados ao fim da requisição.
- Logs: só contagens, tempos e tipo de erro. Sem texto extraído, rótulos, nomes de arquivo ou bytes.
- Textos extraídos das imagens são dados: exibidos escapados; no modo inteligente seguem as regras já existentes.
- Validação de formato pela assinatura binária (mantida) + decodificação real pelo Pillow (novo).

## 7. Não funcionais
- Tempo: ≤ 10 s por imagem de até 1600 px no lado maior; imagens maiores são reduzidas antes do OCR.
- Uma instância do motor de OCR por processo, carregada sob demanda e protegida por lock.
- Windows e Docker com `pip install -r requirements.txt` (sem instalador externo).
- Se as dependências locais não estiverem instaladas, o app continua funcionando sem análise visual local e informa isso.

## 8. Critérios de aceite
1. Sem `GEMINI_API_KEY`, anexar 1–6 imagens e calcular funciona (modo local).
2. Nenhuma requisição de rede durante a análise local (teste com sockets bloqueados).
3. Textos das imagens extraídos e exibidos por tela.
4. Elementos sugeridos com tipo, rótulo, origem e confiança.
5. O usuário consegue ignorar, mudar tipo, editar rótulo, marcar dinâmico, adicionar elemento e classificar a tela.
6. Só elementos confirmados entram no cálculo; repetidos entre texto e imagens ou entre telas contam uma vez.
7. Imagens não alteram Regras de negócio nem Integrações; nada dinâmico sem confirmação.
8. Limitações exibidas.
9. Sem imagens, o resultado é idêntico ao atual (testes de regressão).
10. Modo inteligente continua funcionando quando há chave.
11. Instalação documentada para Windows e Docker; testes automatizados passando.

## 9. Decisões para aprovação
- **D1 — Bibliotecas:** RapidOCR + onnxruntime (OCR), OpenCV headless (já exigido pelo RapidOCR) e Pillow. Tesseract e
  PaddleOCR completo descartados (ver `POC.md`).
- **D2 — Dependências no `requirements.txt` principal** (~300 MB). *Alternativa:* `requirements-visual.txt` opcional,
  deixando a imagem Docker base menor e a análise visual local desativada quando não instalada.
- **D3 — Modo local como padrão também para texto.** Hoje, com chave configurada, o texto vai para o Gemini por padrão.
  Com a mudança, só vai se o usuário escolher "Inteligente". (`BCP_DEFAULT_MODE=inteligente` restaura o comportamento
  atual.)
- **D4 — Revisão obrigatória no modo local com imagens** (duas etapas). O modo inteligente mantém o fluxo atual de uma
  etapa; a revisão também para ele fica como evolução futura.
- **D5 — Regra de combinação texto + imagens** de RF4 (`max` por tipo de elemento; imagens só influenciam Elementos de
  interface). É a forma de usar as imagens sem mudar limiares nem pesos.

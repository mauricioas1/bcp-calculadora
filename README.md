# Calculadora BCP

MVP para estimar Pontos de Complexidade de Negócios (BCP) com HTML/CSS/JavaScript no front-end e Flask no back-end.
A classificação funciona **sem nenhuma API externa** (modo local, padrão) e, opcionalmente, com o Google Gemini (modo inteligente).

## Instalação no Windows

Pré-requisito: Python 3.12 (64 bits). Não é preciso instalar nenhum programa além do Python: o OCR e a detecção de
componentes vêm como pacotes `pip`, com os modelos já incluídos.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Acesse `http://localhost:5000`.

A instalação ocupa cerca de 300 MB a mais por causa da análise visual local (OpenCV, onnxruntime e modelos de OCR).
Na primeira análise de imagens, o carregamento dos modelos leva alguns segundos.

## Instalação com Docker

Pré-requisito: Docker e Docker Compose.

```bash
docker compose up -d --build
docker compose logs -f     # acompanhar
docker compose down        # parar
```

Acesse `http://IP_DO_SERVIDOR:5000`. O build verifica se a análise visual local carrega e falha cedo se faltar alguma
biblioteca do sistema. A imagem fica cerca de 300 MB maior por causa dessas dependências.

## Testes

```bash
python -m unittest discover -s tests -v
```

Os testes da análise visual rodam o OCR de verdade (cerca de 30–40 s no total). Se as dependências visuais não estiverem
instaladas, esses testes são pulados com aviso.

## Modos de análise

| Modo | Padrão | O que usa | Sai algum dado do servidor? |
|---|---|---|---|
| **Local** | Sim | Regras e palavras-chave para o texto; OCR e detecção de componentes para as imagens | Não |
| **Inteligente (IA)** | Não | Google Gemini para texto e imagens | Sim, para o Google |

- O modo é escolhido na tela. "Inteligente" só fica disponível quando `GEMINI_API_KEY` está configurada.
- `BCP_DEFAULT_MODE` (`local` ou `inteligente`, padrão `local`) define o modo inicial.

```powershell
$env:GEMINI_API_KEY = "sua-chave"          # opcional, só para o modo inteligente
$env:BCP_DEFAULT_MODE = "local"
```

Nunca coloque a chave no código ou no Git. Opcionalmente, altere o modelo com `GEMINI_MODEL` (padrão `gemini-2.5-flash`).

## Telas e protótipos

É possível anexar até 6 imagens (PNG, JPG ou WEBP, até 5 MB cada).

### No modo local (padrão)
1. Ao clicar em **Calcular BCP**, o servidor lê os textos das telas (OCR) e sugere componentes: campos, botões, caixas
   de seleção, tabelas, listas, cards, modais e mensagens.
2. Abre-se o painel **Revise os elementos identificados**: marque o que considerar, corrija tipo e rótulo, marque o que
   for dinâmico, adicione o que faltou e diga se cada tela é nova, alteração ou apenas contexto.
3. **Confirmar e calcular** usa só os elementos confirmados (as imagens não são reenviadas).

Regras do cálculo com imagens:
- Para cada tipo de elemento conta-se o **maior valor** entre o texto e as telas: o que aparece nos dois conta uma vez;
  o mesmo elemento em telas diferentes também conta uma vez.
- Imagens só influenciam **Elementos de interface**. Campos obrigatórios e menções a sistemas externos lidos nas telas
  aparecem como indícios, sem alterar Regras de negócio ou Integrações.
- Nada é considerado dinâmico sem marcação do usuário. Pesos e critérios da matriz BCP não mudam.

Limitações (medidas na prova de conceito, `SPECS/analise-visual-local/POC.md`):
- O OCR lê bem textos de interface com fonte a partir de ~12 px; textos de 1–3 caracteres podem ser trocados.
- A detecção de componentes funciona bem em wireframes e formulários simples e erra bastante em interfaces ricas (temas
  escuros, chips, componentes sem borda). Por isso a revisão é obrigatória.
- Tempo: cerca de 1–6 s por imagem em CPU. Imagens maiores que 1600 px são reduzidas antes da análise.

### No modo inteligente
A IA analisa texto e imagens em conjunto, em uma etapa. Se a IA falhar, a aplicação não finge que analisou as imagens:
oferece **Tentar novamente** ou **Calcular só com o texto**.

### Segurança e privacidade (LGPD)
- Modo local: nenhuma chamada de rede; o OCR usa só os modelos instalados e o download automático é bloqueado.
- As imagens são validadas pelo conteúdo do arquivo, ficam só em memória durante a requisição e não são gravadas nem
  registradas em log. O navegador reduz e recodifica as imagens antes do envio, o que remove metadados como a
  localização GPS.
- Limites configuráveis: `BCP_MAX_IMAGE_MB` (padrão 5) e `BCP_MAX_REQUEST_MB` (padrão 20).
- No modo inteligente, texto e imagens vão para o Google Gemini. Não anexe telas com dados pessoais ou financeiros
  reais. No plano gratuito da API, o Google pode usar o conteúdo enviado para melhorar seus produtos; para dados
  corporativos, use um plano pago e revise os termos do provedor.

## Descrição da história

- Digite ou cole a história (20 a 70.000 caracteres) ou use **Importar história de arquivo** (DOCX, TXT ou PDF com
  texto selecionável, até 10 MB; também dá para arrastar o arquivo para o campo). O texto é lido em memória no
  servidor, entra no campo para revisão e não é guardado.
- **Limpar cálculo** recarrega a página (como o F5) e apaga a história, as imagens, o resultado e o histórico.
- Após o cálculo, o quadro **Objetivo da história** mostra o trecho entre os títulos "Informações principais" e
  "1. Contexto"; sem esses títulos, mostra um resumo automático (persona, ação, benefício e escopo identificado).
- Se a história passar muito do tamanho XL (duas ou mais dimensões em XL ou contagens bem acima do limite de XL), um
  popup recomenda quebrá-la. O aviso não altera os pontos.
- Por LGPD e compliance, não use dados pessoais nem financeiros reais no texto ou nas telas.

## Distribuição da complexidade por especialidade

Abaixo do resultado, a seção **Distribuição da complexidade por especialidade** reparte os mesmos pontos BCP entre
Back-end e Front-end. Não altera a matriz BCP e não representa horas de esforço.

- Cada evidência (texto, telas revisadas ou análise da IA) vira uma responsabilidade técnica de um catálogo versionado
  (`distribution/catalog.py`), com peso Back-end/Front-end e fundamento documentados.
- Força: fato = 1,0; indício = 0,5 (presença, não contagem). Por dimensão:
  `participação Back-end = Σ(força × peso) ÷ Σ força`; `Back-end = arred(BCP × participação; 0,1)`;
  `Front-end = BCP − Back-end`. A soma Back-end + Front-end + A definir é sempre igual ao total.
- Sem nenhuma evidência de tela, tudo vai para Back-end; sem nenhuma evidência de servidor, tudo vai para Front-end
  (com aviso). Dimensão sem evidência própria segue a proporção das demais; sem evidência alguma, fica "a definir".
- A seção mostra a **Memória de cálculo** (recolhível). A validação manual e a exportação JSON não estão mais na tela;
  o endpoint `POST /api/distribuicao/validar` continua disponível na API.
- Os pesos do catálogo são uma calibração inicial: revise-os com a Engenharia e incremente a versão ao mudar.

## Regra de pontuação

O cálculo soma três dimensões, usando a sequência Fibonacci definida no documento:

- XS = 1
- S = 2
- M = 3
- L = 5
- XL = 8

Dimensões: regras de negócio, elementos de interface e integrações/fronteiras. O resultado mostra um resumo executivo,
a distribuição entre as dimensões, os fatores identificados e as seções expansíveis "Detalhes da análise" e
"Evidências da análise visual". O histórico fica apenas na memória do navegador; não há banco de dados nem autenticação.

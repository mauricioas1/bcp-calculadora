<div align="center">

<img src="static/img/roadcard-logo.svg" alt="Roadcard" height="72">

# Calculadora BCP

**Estimativa de complexidade de histórias de software baseada em critérios objetivos, explicáveis e rastreáveis.**

![Python](https://img.shields.io/badge/Python-3.12-0046B0?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-0046B0?logo=flask&logoColor=white)
![Testes](https://img.shields.io/badge/testes-unittest-1DAEFF)
![Modo padrão](https://img.shields.io/badge/modo%20padr%C3%A3o-100%25%20local-1DAEFF)
![Docker](https://img.shields.io/badge/Docker-pronto-0046B0?logo=docker&logoColor=white)

</div>

---

## Sumário

- [Visão geral](#visão-geral)
- [Objetivos do projeto](#objetivos-do-projeto)
- [Funcionalidades](#funcionalidades)
- [Como funciona](#como-funciona)
- [Metodologia BCP](#metodologia-bcp)
- [Modos de análise](#modos-de-análise)
- [Arquitetura](#arquitetura)
- [Instalação e execução](#instalação-e-execução)
- [Configuração](#configuração)
- [API](#api)
- [Testes e qualidade](#testes-e-qualidade)
- [Segurança, privacidade e LGPD](#segurança-privacidade-e-lgpd)
- [Limitações conhecidas](#limitações-conhecidas)
- [Documentação técnica](#documentação-técnica)
- [Como contribuir](#como-contribuir)

---

## Visão geral

A **Calculadora BCP** mede a complexidade de negócio de uma história de usuário em **Business Complexity Points (BCP)**,
uma unidade de medida de software baseada em critérios padronizados e na sequência Fibonacci. A metodologia segue o
documento interno *Pontos de Complexidade de Negócios* (`PONTOS DE COMPLEXIDADE DE NEGÓCIOS.docx`).

Em vez de depender só da percepção do time, a ferramenta lê a descrição da história e, opcionalmente, as telas e
protótipos. Ela classifica três dimensões de complexidade, calcula o total e **explica cada decisão** com os trechos do
texto que a sustentam.

> **Status:** MVP em evolução. Funciona sem banco de dados, sem autenticação e, no modo padrão, sem nenhuma chamada de
> rede.

## Objetivos do projeto

| Objetivo | Como a calculadora atende |
|---|---|
| **Reduzir a subjetividade das estimativas** | Aplica a mesma matriz de critérios a toda história; a mesma descrição gera sempre o mesmo resultado no modo local. |
| **Tornar a estimativa explicável** | Cada dimensão mostra o tamanho, o critério aplicado, os fatores (fato, indício ou inferência) e os trechos da história usados. |
| **Apoiar o refinamento e o planejamento** | Resumo executivo, distribuição percentual entre dimensões e divisão dos pontos entre Back-end e Front-end. |
| **Sinalizar histórias grandes demais** | Alerta quando o cálculo passa muito do tamanho máximo (XL) e sugere como quebrar a história. |
| **Proteger dados e cumprir a LGPD** | Processamento local por padrão, nada é gravado em disco ou em log e há um aviso explícito sobre dados pessoais e financeiros. |
| **Ser simples de operar** | Sem etapa de build, sem banco de dados; roda com `python app.py` ou com um único `docker compose up`. |

## Funcionalidades

- **Descrição da história:** digitação livre de 20 a 70.000 caracteres ou **importação de arquivo DOCX, TXT ou PDF**
  (botão ou arrastar e soltar). O texto entra no campo para revisão antes do cálculo.
- **Classificação em três dimensões:** Regras de negócio, Elementos de interface e Integrações e fronteiras, de XS a XL.
- **Resultado explicado:** resumo executivo, dimensão principal, distribuição percentual e fatores ancorados em trechos
  da história, com detalhes técnicos em seções recolhíveis.
- **Objetivo da história:** exibe o trecho entre os títulos "Informações principais" e "1. Contexto" do modelo de
  história; sem esse modelo, gera um resumo com persona, ação, benefício e escopo identificado.
- **Telas e protótipos:** até 6 imagens (PNG, JPG ou WEBP). No modo local, OCR e detecção de componentes sugerem os
  elementos, e **o usuário revisa e confirma** o que entra no cálculo.
- **Distribuição por especialidade:** reparte os mesmos pontos entre Back-end e Front-end com base em um catálogo
  versionado de responsabilidades, com memória de cálculo.
- **Alerta de quebra de história:** popup quando duas ou mais dimensões ficam em XL ou quando as contagens passam muito
  do limite de XL.
- **Histórico da sessão:** lista as histórias calculadas na sessão do navegador. O botão **Limpar cálculo** recomeça do
  zero.

## Como funciona

```mermaid
flowchart LR
    A[Descrição da história<br/>texto ou DOCX/TXT/PDF] --> C{Motor de classificação}
    B[Telas e protótipos<br/>opcional] --> R[OCR + detecção local<br/>revisão do usuário]
    R --> C
    C --> D[Tamanho por dimensão<br/>XS · S · M · L · XL]
    D --> E[Pontuação Fibonacci<br/>1 · 2 · 3 · 5 · 8]
    E --> F[Explicação<br/>resumo, fatores, critérios]
    E --> G[Distribuição<br/>Back-end × Front-end]
    E --> H[Alerta de quebra<br/>e objetivo da história]
```

O processamento tem três camadas independentes:

1. **Motor:** decide o tamanho de cada dimensão. No modo local, usa regras e expressões regulares sobre o texto
   normalizado; no modo inteligente, usa o Google Gemini com um prompt montado a partir da matriz BCP.
2. **Pontuação:** converte os tamanhos em pontos e soma o total.
3. **Explicação:** gera os textos, fatores e indicadores exibidos. **Ela nunca altera tamanhos nem pontos.**

## Metodologia BCP

### Escala

| Tamanho | XS | S | M | L | XL |
|---|:-:|:-:|:-:|:-:|:-:|
| **Pontos** | 1 | 2 | 3 | 5 | 8 |

O total da história é a soma das três dimensões (de 3 a 24 pontos).

### Dimensões e critérios

| Dimensão | XS | S | M | L | XL |
|---|---|---|---|---|---|
| **Regras de negócio** | Instruções diretas, fórmulas simples ou validações | Processo com poucas etapas e nenhum ponto de decisão | Processo com poucas etapas e poucos pontos de decisão | Muitas etapas e/ou muitos pontos de decisão | Acima do nível L: muitas etapas combinadas com muitas decisões |
| **Elementos de interface** | Até 5 elementos estáticos em contexto existente | Até 5 elementos estáticos em novo contexto | Até 5 elementos dinâmicos em novo contexto | Mais de 5 elementos ou vários dinâmicos | Interface complexa, com muitos elementos dinâmicos |
| **Integrações e fronteiras** | Banco de dados e/ou UI não cruzam fronteiras | Troca de informação com dispositivo físico | Serviço remoto com informação perene | Serviço remoto com informação efêmera | Várias integrações remotas com trocas pontuais |

Os níveis sem descrição própria no documento original estão sinalizados na interface. Os critérios ficam em `CRITERIA`
(`app.py`) e a versão exibida ao usuário em `CRITERIA_DISPLAY` (`explanation.py`).

## Modos de análise

| Modo | Padrão | Texto | Imagens | Sai algum dado do servidor? |
|---|:-:|---|---|---|
| **Local** | ✅ | Regras e palavras-chave (`local_classifier.py`) | OCR (RapidOCR) e OpenCV, com revisão obrigatória | **Não** |
| **Inteligente (IA)** | — | Google Gemini | Google Gemini (texto e imagens em uma etapa) | Sim, para o Google |

- O modo inteligente só aparece na tela quando o servidor tem `GEMINI_API_KEY`. Sem chave, a aplicação funciona
  inteiramente no modo local e o seletor de modo fica oculto.
- Mesmo com a chave configurada, o texto só vai para a IA quando o usuário escolhe o modo inteligente.
- Se a IA falhar com imagens, a aplicação não finge que as analisou: oferece **Tentar novamente** ou **Calcular só com o
  texto**.

### Telas e protótipos no modo local

1. O servidor lê os textos das telas (OCR) e sugere componentes: campos, botões, caixas de seleção, tabelas, listas,
   cards, modais e mensagens.
2. O usuário revisa: marca o que considerar, corrige tipo e rótulo, indica o que é dinâmico e classifica cada tela como
   nova, alteração ou contexto.
3. O cálculo usa **apenas os elementos confirmados**. Para cada tipo de elemento, vale o maior valor entre o texto e as
   telas, sem contagem dupla.

As imagens influenciam **somente Elementos de interface**. Campos obrigatórios e sistemas externos lidos nas telas
aparecem como indícios para validação humana, sem alterar Regras de negócio ou Integrações.

### Distribuição por especialidade

Reparte os mesmos pontos BCP entre **Back-end** e **Front-end**, sem alterar a matriz e **sem representar horas de
esforço**.

- Cada evidência vira uma responsabilidade de um catálogo versionado (`distribution/catalog.py`), com peso e fundamento
  documentados.
- Força: fato = 1,0; indício = 0,5. Por dimensão: `participação Back-end = Σ(força × peso) ÷ Σ força`.
- Conservação garantida: `Back-end + Front-end + A definir = total`, em décimos exatos.
- A **Memória de cálculo** mostra a fórmula aplicada a cada dimensão.

## Arquitetura

### Tecnologias

| Camada | Tecnologia |
|---|---|
| Back-end | Python 3.12, Flask 3.1, Waitress (produção) |
| Front-end | HTML, CSS e JavaScript puros, sem frameworks e sem etapa de build |
| Análise visual local | RapidOCR (ONNX Runtime), OpenCV headless, Pillow |
| Leitura de arquivos | `pypdf` para PDF; DOCX e TXT com a biblioteca padrão |
| IA (opcional) | Google Gemini via `urllib`, sem SDK |
| Testes | `unittest` da biblioteca padrão |
| Implantação | Docker e Docker Compose |

### Estrutura do repositório

```text
bcp-calculadora/
├── app.py                 # Rotas Flask, validação de entrada, pontuação e integração com o Gemini
├── local_classifier.py    # Motor local: regras, padrões e limiares por dimensão
├── explanation.py         # Resumo, fatores, critérios, objetivo da história e alerta de quebra
├── story_files.py         # Extração de texto de DOCX, TXT e PDF (em memória)
├── uploads.py             # Validação de imagens (tipo real, tamanho, limites configuráveis)
├── multimodal.py          # Prompt e validação da análise de imagens pela IA
├── visual/                # Análise visual local: pré-processamento, OCR, componentes e revisão
├── distribution/          # Distribuição Back-end × Front-end: catálogo, evidências e motor
├── templates/index.html   # Página única da aplicação
├── static/                # JavaScript, CSS e identidade visual Roadcard
├── tests/                 # Testes automatizados (API, motor, explicação, visual, distribuição)
├── SPECS/                 # Especificações, planos e roteiros de teste de cada evolução
├── Dockerfile
└── docker-compose.yml
```

## Instalação e execução

### Pré-requisitos

- Python **3.12 (64 bits)**, ou Docker com Docker Compose.
- Cerca de 300 MB de espaço para as dependências da análise visual local (OpenCV, ONNX Runtime e modelos de OCR, que já
  vêm nos pacotes `pip`).

### Execução local

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate      # Linux/macOS
pip install -r requirements.txt
python app.py
```

Acesse **http://localhost:5000**.

> A aplicação roda com `debug=False`: alterações em `templates/` só aparecem depois de reiniciar o servidor. Na primeira
> análise de imagens, o carregamento dos modelos de OCR leva alguns segundos.

### Execução com Docker

```bash
docker compose up -d --build   # sobe a aplicação (servida pelo Waitress)
docker compose logs -f         # acompanha os logs
docker compose down            # encerra
```

Acesse `http://IP_DO_SERVIDOR:5000`. O build valida as dependências da análise visual e da leitura de PDF e falha cedo
se faltar alguma biblioteca.

## Configuração

Todas as configurações são variáveis de ambiente opcionais (veja `.env.example`).

| Variável | Padrão | Descrição |
|---|---|---|
| `BCP_DEFAULT_MODE` | `local` | Modo inicial da tela: `local` ou `inteligente`. |
| `GEMINI_API_KEY` | *(vazio)* | Chave do Google Gemini. Sem ela, só o modo local fica disponível. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Modelo usado no modo inteligente. |
| `BCP_MAX_IMAGE_MB` | `5` | Tamanho máximo de cada imagem, em MB. |
| `BCP_MAX_REQUEST_MB` | `20` | Tamanho máximo de cada requisição, em MB. |

> Nunca coloque a chave de API no código nem no Git. O arquivo `.env` está no `.gitignore`.

## API

| Método | Rota | Finalidade |
|---|---|---|
| `GET` | `/` | Página da aplicação. |
| `GET` | `/api/options` | Pontuação, limites de upload e modos disponíveis (`ai_available`, `default_mode`, `visual_local_available`). |
| `POST` | `/api/classificar` | Classifica a história (JSON ou `multipart/form-data` com imagens) e devolve tamanhos, pontos e a análise completa. |
| `POST` | `/api/imagens/analisar` | Modo local, etapa 1: OCR e detecção de componentes para revisão do usuário. |
| `POST` | `/api/historia/arquivo` | Extrai o texto de um arquivo DOCX, TXT ou PDF de até 10 MB. |
| `POST` | `/api/calculate` | Calcula o total a partir de tamanhos escolhidos manualmente. |
| `POST` | `/api/distribuicao/validar` | Aplica ajustes validados à distribuição por especialidade (sem uso na interface atual). |

As mensagens de erro são em português e trazem um `code` estável (`ai_unavailable`, `review_required`,
`invalid_upload`, `invalid_story_file`, entre outros) para tratamento no cliente.

## Testes e qualidade

```bash
python -m unittest discover -s tests -v                       # suíte completa
python -m unittest tests.test_visual.ReviewMergeTest          # exemplo: um grupo específico
```

- A suíte cobre API, motor local, explicação, análise visual, uploads, leitura de arquivos, distribuição e empacotamento
  Docker.
- **Regras de classificação congeladas:** `tests/test_local_classifier.py` grava os tamanhos de histórias de
  referência. Mudar padrões ou limiares que alteram o tamanho quebra esse teste de propósito, e a atualização exige
  aprovação.
- A IA é sempre simulada nos testes. Os testes visuais rodam o OCR real e são pulados se as dependências não estiverem
  instaladas.
- Imagens e documentos de teste são gerados em memória, sem arquivos binários no repositório.

## Segurança, privacidade e LGPD

- **Modo local sem rede:** texto, imagens e arquivos são processados apenas no servidor da aplicação, e o download
  automático de modelos de OCR é bloqueado.
- **Nada é persistido:** imagens e arquivos ficam só em memória durante a requisição; não são gravados em disco nem
  registrados em log, assim como o conteúdo das histórias.
- **Minimização de dados:** o navegador reduz e recodifica as imagens antes do envio (o que remove metadados como GPS)
  e envia nomes genéricos (`tela-N.webp`, `historia.<ext>`); os nomes reais dos arquivos não saem do navegador.
- **Validação de entrada:** o tipo das imagens é conferido pelo conteúdo do arquivo; os limites de tamanho valem por
  arquivo e por requisição; arquivos DOCX passam por proteções contra *zip bomb* e entidades XML.
- **Saída segura:** todo texto vindo da história, das imagens ou da IA é escapado antes de ser exibido.
- **Aviso ao usuário:** por exigência da LGPD e das regras de compliance, a interface orienta a não usar dados pessoais
  nem financeiros reais e a preferir dados fictícios ou mascarados.
- **Modo inteligente:** texto e imagens são enviados ao Google Gemini. No plano gratuito da API, o Google pode usar o
  conteúdo para melhorar seus produtos; para dados corporativos, use um plano pago e revise os termos do provedor.

## Limitações conhecidas

- O motor local é **heurístico**: reconhece termos e padrões do texto, não o significado completo da história. Revise o
  resultado antes de usá-lo como estimativa final.
- A detecção visual de componentes funciona bem em wireframes e formulários simples e erra mais em interfaces ricas
  (temas escuros, componentes sem borda). Por isso a revisão do usuário é obrigatória. Medições em
  `SPECS/analise-visual-local/POC.md`.
- PDFs escaneados (sem texto selecionável) e arquivos `.doc` antigos não são lidos.
- O histórico existe apenas na sessão do navegador: recarregar a página o apaga.
- A distribuição Back-end × Front-end usa pesos de calibração inicial, que devem ser revisados pela Engenharia.

## Documentação técnica

Cada evolução do produto tem especificação, plano, tarefas e roteiro de testes em `SPECS/`:

| Pasta | Tema |
|---|---|
| `SPECS/melhoria-visualizacao-bcp/` | Resultado explicável: resumo executivo, fatores e detalhes da análise. |
| `SPECS/analise-multimodal-bcp/` | Análise de texto e imagens com IA. |
| `SPECS/analise-visual-local/` | Análise visual sem IA, com prova de conceito e medições. |
| `SPECS/distribuicao-bcp-especialidades/` | Distribuição dos pontos entre Back-end e Front-end. |

Orientações para manutenção do código (pontos que dependem de vários arquivos) estão em `CLAUDE.md`.

## Como contribuir

1. Crie uma branch a partir da `main`.
2. Mantenha textos de interface, mensagens de erro e prompts em **português do Brasil**.
3. Use as variáveis de cor de `static/style.css` (identidade visual Roadcard) em vez de cores fixas.
4. Rode a suíte completa de testes antes de abrir o pull request.
5. Escreva as mensagens de commit no padrão **Conventional Commits** (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`).
6. Ao criar um módulo Python novo, inclua-o no `Dockerfile` (o teste `tests/test_packaging.py` verifica isso).

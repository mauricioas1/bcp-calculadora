# PLAN — Análise visual local

## Fluxo

```
Modo local, com imagens
  navegador ──(multipart: story, images)──► POST /api/imagens/analisar
                                              uploads.validate_images (assinatura, tamanho, quantidade)
                                              visual_local.analyze(images)   ← Pillow decode/limite px/redução
                                                 ├─ ocr.py (RapidOCR, lock, sem rede)
                                                 └─ components.py (OpenCV: retângulos, tabelas, linhas)
                                              dedupe entre telas + marca "já citado na história"
             ◄──── {screens:[{texts, elements, limitations}], ...}  (nada é guardado no servidor)
  painel de revisão (usuário confirma/corrige)
  navegador ──(JSON: story, mode=local, visual_review)──► POST /api/classificar
                                              local_classifier.analyze_locally(story)
                                              visual_merge.apply(review) → ajusta só Elementos de interface (RF4)
                                              _score / explanation.build_analysis(mode="local_visual")
             ◄──── resultado

Modo inteligente: fluxo atual (multimodal.py) sem mudanças.
Sem imagens: fluxo atual; `mode` decide local x IA (D3).
```

## Módulos

### Novo pacote `visual/`
- `visual/__init__.py`: `available()` (dependências importáveis?), `analyze(images, story)`.
- `visual/preprocess.py` (Pillow): decodifica a partir de bytes, `Image.MAX_IMAGE_PIXELS` (ex.: 40 MP), aplica EXIF
  transpose, converte para RGB, reduz para ≤ 1600 px, devolve `numpy` BGR. Erro de decodificação → limitação da tela.
- `visual/ocr.py`: carrega `RapidOCR` uma vez (lazy, `threading.Lock`), aponta explicitamente para os modelos
  empacotados e desativa qualquer download; devolve `[{text, score, box}]`.
- `visual/components.py`: regras da PoC refatoradas e testáveis (`detect_rects`, `detect_tables`, `detect_line_inputs`,
  `classify`, `attach_labels`), com confiança calculada por regra (ex.: campo com borda e rótulo = alta; só geometria =
  baixa).
- `visual/vocabulary.py`: termos de botão ("salvar", "enviar", "confirmar"…), mensagem ("erro", "sucesso"…), sistemas
  externos (reaproveita `NAMED_SYSTEMS` de `local_classifier`) — usados para **sugerir** tipo e indícios.
- `visual/merge.py`: normalização de rótulos, agrupamento entre telas, marcação "já citado na história", e
  `apply_review(story_analysis, review)` para RF4.

### `app.py`
- `POST /api/imagens/analisar`: valida, chama `visual.analyze`, responde a sugestão. Sem rede; sem persistência.
- `POST /api/classificar`: aceita `mode` (`local`|`inteligente`) e `visual_review` (JSON validado e limitado: ≤ 6 telas,
  ≤ 60 elementos, strings ≤ 80). Modo inteligente com imagens → fluxo multimodal atual.
- `/api/options`: `ai_available`, `default_mode`, `visual_local_available`.
- `BCP_DEFAULT_MODE`.

### `local_classifier.py`
- Exporta as contagens por tipo de elemento de interface (hoje só a contagem total) para `merge.apply_review` aplicar o
  `max` por tipo. **Limiares não mudam**; teste de baseline continua valendo para texto puro.

### `explanation.py`
- `mode="local_visual"`, fatores com `fonte` "Tela N" + "confirmado pelo usuário", bloco `visual` com
  sugerido/confirmado/descartado e `limitations`.

### Front-end
- Seletor de modo (Local / Inteligente) acima do botão; "Inteligente" desabilitado com explicação quando não há chave.
- `static/review.js`: painel de revisão (tabela por tela com checkbox, select de tipo, campo de rótulo, checkbox
  dinâmico, "+ Adicionar elemento", classificação da tela), "Confirmar e calcular", "Voltar".
- `app.js`: fluxo em duas etapas; indicador "Analisando imagens localmente (Tela 2 de 4)…"; render de limitações.

### Infra
- `requirements.txt` (D2): `opencv-python-headless`, `rapidocr`, `onnxruntime`, `Pillow` com versões fixadas.
- `Dockerfile`: copiar `visual/`; verificar se a imagem `python:3.12-slim` precisa de `libgomp1` para o onnxruntime.
- README: instalação Windows (`pip`, sem instalador externo) e Docker; tempo esperado; limitações; modos.

## Riscos
| Risco | Mitigação |
|---|---|
| Detecção ruim em interfaces ricas (medido na PoC) | Revisão obrigatória; confiança por elemento; limitações visíveis; nada conta sem confirmação. |
| Tempo de OCR (até ~30 s para 6 capturas longas) | Redução para 1600 px; progresso por tela; timeout por imagem com limitação registrada. |
| Download de modelos em produção | Caminhos de modelo explícitos; teste com sockets bloqueados. |
| Imagem Docker +300 MB | D2 com alternativa opcional. |
| Concorrência no OCR | Lock; uma instância por processo. |
| Docker não testável nesta máquina | Documentar e marcar como pendente; validar em ambiente com Docker. |
| Regressão do cálculo textual | Baseline de tamanhos + teste do corpo do Gemini continuam no CI local. |

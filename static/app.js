const currentTotal = document.querySelector('#current-total');
const history = document.querySelector('#history');
const classifyButton = document.querySelector('#classify-button');
const storyDescription = document.querySelector('#story-description');
const aiStatus = document.querySelector('#ai-status');
const summary = document.querySelector('#summary');
const summaryMain = document.querySelector('#summary-main');
const summaryText = document.querySelector('#summary-text');
const distributionBar = document.querySelector('#distribution-bar');
const distributionLegend = document.querySelector('#distribution-legend');
const factorLegend = document.querySelector('#factor-legend');
const storyObjective = document.querySelector('#story-objective');
const storyObjectiveText = document.querySelector('#story-objective-text');
const storyObjectiveDetails = document.querySelector('#story-objective-details');
const storyObjectiveSource = document.querySelector('#story-objective-source');
const splitDialog = document.querySelector('#split-dialog');
const splitReasons = document.querySelector('#split-dialog-reasons');
const splitHow = document.querySelector('#split-dialog-how');
const analysisDetails = document.querySelector('#analysis-details');
const technicalDetails = document.querySelector('#technical-details');
const buttonLabel = classifyButton.querySelector('.button-label');
const failureActions = document.querySelector('#failure-actions');
const retryButton = document.querySelector('#retry-button');
const textOnlyButton = document.querySelector('#text-only-button');
const analysisSection = document.querySelector('.analysis');
const analysisMeta = document.querySelector('#analysis-meta');
const visualSummary = document.querySelector('#visual-summary');
const visualContribution = document.querySelector('#visual-contribution');
const visualElements = document.querySelector('#visual-elements');
const humanReview = document.querySelector('#human-review');
const humanReviewList = document.querySelector('#human-review-list');
const visualDetails = document.querySelector('#visual-details');
const visualEvidence = document.querySelector('#visual-evidence');
const useLocalButton = document.querySelector('#use-local-button');
const mainActions = document.querySelector('#main-actions');
const reviewConfirm = document.querySelector('#review-confirm');
const reviewBack = document.querySelector('#review-back');
const reviewConfirmLabel = reviewConfirm.querySelector('.button-label');
const privacyNote = document.querySelector('#privacy-note');
const modeSelector = document.querySelector('#mode-selector');
const visualLimitations = document.querySelector('#visual-limitations');
const visualLimitationsList = document.querySelector('#visual-limitations-list');
const modeInputs = document.querySelectorAll('input[name="analysis-mode"]');
const review = window.BcpReview;
let aiAvailable = false;
const PRIVACY = {
  local: 'Por exigência da LGPD e das regras de compliance, não use dados pessoais (nome, CPF, e-mail, telefone, endereço) nem dados financeiros reais (cartão, conta, saldo) nas telas ou na descrição da história. Use dados fictícios ou mascarados. No modo local, tudo é processado apenas neste servidor e nada é enviado a terceiros.',
  inteligente: 'Por exigência da LGPD e das regras de compliance, não use dados pessoais (nome, CPF, e-mail, telefone, endereço) nem dados financeiros reais (cartão, conta, saldo) nas telas ou na descrição da história. Use dados fictícios ou mascarados. No modo inteligente, o texto e as imagens são enviados ao Google Gemini, um serviço externo.',
};

const CATEGORIES = ['business_rules', 'interface_elements', 'boundaries'];
const FACTOR_LABELS = { fato: 'Fato', indicio: 'Indício', inferencia: 'Inferência' };
const DIMENSION_LABELS = { business_rules: 'Regras de negócio', interface_elements: 'Elementos de interface', boundaries: 'Integrações e fronteiras' };
const MAX_STORY_CHARS = 70000;
let stories = [];
let screenSnapshot = [];
const attachments = window.BcpAttachments;

storyDescription.maxLength = MAX_STORY_CHARS;
storyDescription.addEventListener('input', () => {
  markObjectiveStale();
  if (storyDescription.value.length > MAX_STORY_CHARS) {
    storyDescription.value = storyDescription.value.slice(0, MAX_STORY_CHARS);
  }
  if (storyDescription.value.length >= MAX_STORY_CHARS) {
    aiStatus.textContent = 'Limite de 70.000 caracteres atingido.';
  }
});

const storyFileInput = document.querySelector('#story-file-input');
const storyFileButton = document.querySelector('#story-file-button');
const storyFileStatus = document.querySelector('#story-file-status');
const STORY_FILE_EXTENSIONS = ['docx', 'txt', 'pdf'];
const MAX_STORY_FILE_BYTES = 10 * 1024 * 1024;

storyFileButton.addEventListener('click', () => storyFileInput.click());
storyFileInput.addEventListener('change', () => {
  const [file] = storyFileInput.files;
  storyFileInput.value = '';
  if (file) importStoryFile(file);
});
storyDescription.addEventListener('dragover', (event) => {
  if (!event.dataTransfer.types.includes('Files')) return;
  event.preventDefault();
  storyDescription.classList.add('is-dragging');
});
storyDescription.addEventListener('dragleave', () => storyDescription.classList.remove('is-dragging'));
storyDescription.addEventListener('drop', (event) => {
  if (!event.dataTransfer.files.length) return;
  event.preventDefault();
  storyDescription.classList.remove('is-dragging');
  importStoryFile(event.dataTransfer.files[0]);
});

async function importStoryFile(file) {
  const extension = (file.name.split('.').pop() || '').toLowerCase();
  if (!STORY_FILE_EXTENSIONS.includes(extension)) {
    storyFileStatus.textContent = extension === 'doc'
      ? 'Arquivos .doc antigos não são aceitos. Salve como .docx e envie de novo.'
      : 'Formato não aceito. Envie um arquivo DOCX, TXT ou PDF.';
    return;
  }
  if (file.size > MAX_STORY_FILE_BYTES) {
    storyFileStatus.textContent = 'O arquivo passa de 10 MB.';
    return;
  }
  if (storyDescription.value.trim() && !window.confirm('O campo já tem uma descrição. Substituir pelo texto do arquivo?')) return;

  // O servidor só lê o texto; o nome real do arquivo não é enviado.
  const form = new FormData();
  form.append('file', file, `historia.${extension}`);
  storyFileButton.disabled = true;
  storyFileStatus.textContent = 'Lendo o arquivo…';
  try {
    const response = await fetch('/api/historia/arquivo', { method: 'POST', body: form });
    const result = await readJson(response);
    if (!response.ok) {
      storyFileStatus.textContent = result.error || 'Não foi possível ler o arquivo.';
      return;
    }
    storyDescription.value = result.text;
    markObjectiveStale();
    storyFileStatus.textContent = result.truncated
      ? `Texto de “${file.name}” importado, mas cortado em 70.000 caracteres (o arquivo tem ${result.chars.toLocaleString('pt-BR')}). Revise o final da descrição.`
      : `Texto de “${file.name}” importado (${result.text.length.toLocaleString('pt-BR')} caracteres). Revise antes de calcular.`;
    storyDescription.focus();
    storyDescription.setSelectionRange(0, 0);
    storyDescription.scrollTop = 0;
  } catch (error) {
    storyFileStatus.textContent = error.message || 'Não foi possível ler o arquivo.';
  } finally {
    storyFileButton.disabled = false;
  }
}

fetch('/api/options')
  .then((response) => response.json())
  .then((options) => {
    aiAvailable = Boolean(options.ai_available);
    // Sem chave de IA no servidor só existe o modo local, então a escolha de modo nem aparece.
    modeSelector.hidden = !aiAvailable;
    const initial = options.ai_available ? options.default_mode : 'local';
    document.querySelector(`input[name="analysis-mode"][value="${initial}"]`).checked = true;
    updatePrivacy();
  })
  .catch(() => {});

modeInputs.forEach((input) => input.addEventListener('change', () => {
  updatePrivacy();
  closeReview('');
}));
document.addEventListener('attachments-changed', () => {
  if (review.isOpen()) closeReview('As imagens mudaram. Clique em Calcular BCP para analisá-las novamente.');
});

classifyButton.addEventListener('click', () => start({ textOnly: false }));
// Mesmo efeito do F5: recarrega a página e descarta tudo o que está só na memória do navegador.
// Os campos são esvaziados antes porque alguns navegadores restauram o texto digitado ao recarregar.
document.querySelector('#clear-button').addEventListener('click', () => {
  storyDescription.value = '';
  window.location.reload();
});
retryButton.addEventListener('click', () => start({ textOnly: false }));
textOnlyButton.addEventListener('click', () => start({ textOnly: true }));
useLocalButton.addEventListener('click', () => {
  document.querySelector('input[name="analysis-mode"][value="local"]').checked = true;
  updatePrivacy();
  start({ textOnly: false });
});
reviewBack.addEventListener('click', () => closeReview('Revisão cancelada.'));
reviewConfirm.addEventListener('click', confirmReview);

function currentMode() {
  return document.querySelector('input[name="analysis-mode"]:checked').value;
}

function updatePrivacy() {
  privacyNote.textContent = PRIVACY[currentMode()];
}

function closeReview(message) {
  review.hide();
  mainActions.hidden = false;
  if (message) aiStatus.textContent = message;
}

function readStory() {
  const story = storyDescription.value.trim();
  if (story.length < 20) {
    aiStatus.textContent = 'Descreva a história com pelo menos 20 caracteres.';
    storyDescription.focus();
    return null;
  }
  return story;
}

function start({ textOnly }) {
  if (!textOnly && attachments.count() > 0 && currentMode() === 'local') {
    analyzeLocally();
  } else {
    calculate({ textOnly });
  }
}

// Modo local com imagens, etapa 1: análise no servidor (sem rede) e abertura da revisão.
async function analyzeLocally() {
  const story = readStory();
  if (!story) return;
  const imageCount = attachments.count();
  setBusy(true, `Analisando ${imageCount === 1 ? 'a imagem' : `as ${imageCount} imagens`} localmente…`);
  failureActions.hidden = true;
  attachments.showErrors([]);
  try {
    const form = new FormData();
    form.append('story', story);
    (await attachments.preparedFiles()).forEach((file) => form.append('images', file));
    aiStatus.textContent = `Lendo textos e componentes ${imageCount === 1 ? 'da imagem' : `das ${imageCount} imagens`} (pode levar alguns segundos por imagem)…`;
    const response = await fetch('/api/imagens/analisar', { method: 'POST', body: form });
    const result = await readJson(response);
    if (!response.ok) {
      handleFailure(result, response.status);
      return;
    }
    screenSnapshot.forEach((screen) => URL.revokeObjectURL(screen.url));
    screenSnapshot = attachments.snapshot();
    review.show(result, screenSnapshot);
    mainActions.hidden = true;
    reviewConfirmLabel.textContent = 'Confirmar e calcular';
    aiStatus.textContent = 'Revise os elementos sugeridos e clique em "Confirmar e calcular".';
  } catch (error) {
    aiStatus.textContent = error.message || 'Não foi possível analisar as imagens agora.';
    failureActions.hidden = false;
  } finally {
    setBusy(false);
  }
}

// Modo local com imagens, etapa 2: cálculo com a revisão (as imagens não são reenviadas).
async function confirmReview() {
  const story = readStory();
  if (!story) return;
  setBusy(true, 'Calculando com os elementos confirmados…');
  try {
    const response = await fetch('/api/classificar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ story, mode: 'local', visual_review: review.getReview(), image_count: review.count() }),
    });
    const result = await readJson(response);
    if (!response.ok) {
      aiStatus.textContent = result.error || 'Não foi possível calcular.';
      return;
    }
    renderAnalysis(result.analysis);
    const distribution = window.BcpDistribution.render(result.analysis.distribution, { title: storyTitle(story), sizes: result.sizes });
    stories.push({ name: storyTitle(story), total: result.total, values: result.values, distribution });
    renderHistory();
    reviewConfirmLabel.textContent = 'Recalcular com esta revisão';
    aiStatus.textContent = statusMessage(result);
    showSplitSuggestion(result.analysis.split_suggestion);
  } catch (error) {
    aiStatus.textContent = error.message || 'Não foi possível calcular agora.';
  } finally {
    setBusy(false);
  }
}

async function calculate({ textOnly }) {
  const story = readStory();
  if (!story) return;

  const imageCount = attachments.count();
  const withImages = imageCount > 0 && !textOnly;
  setBusy(true, withImages
    ? `Analisando a história e ${imageCount === 1 ? '1 imagem' : `${imageCount} imagens`}…`
    : 'Calculando…');
  failureActions.hidden = true;
  attachments.showErrors([]);

  try {
    const response = await fetch('/api/classificar', await buildRequest(story, { textOnly, imageCount }));
    const result = await readJson(response);
    if (!response.ok) {
      handleFailure(result, response.status);
      return;
    }

    if (withImages) {
      screenSnapshot.forEach((screen) => URL.revokeObjectURL(screen.url));
      screenSnapshot = attachments.snapshot();
    }
    renderAnalysis(result.analysis);
    const distribution = window.BcpDistribution.render(result.analysis.distribution, { title: storyTitle(story), sizes: result.sizes });
    stories.push({ name: storyTitle(story), total: result.total, values: result.values, distribution });
    renderHistory();
    aiStatus.textContent = statusMessage(result);
    showSplitSuggestion(result.analysis.split_suggestion);
  } catch (error) {
    aiStatus.textContent = error.message || 'Não foi possível calcular agora.';
    if (withImages) failureActions.hidden = false;
  } finally {
    setBusy(false);
  }
}

async function buildRequest(story, { textOnly, imageCount }) {
  const mode = currentMode();
  if (imageCount === 0) {
    return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ story, mode }) };
  }
  const form = new FormData();
  form.append('story', story);
  form.append('mode', mode);
  if (textOnly) {
    // As imagens não são enviadas: só a quantidade, para o resultado avisar que não foram analisadas.
    form.append('text_only', '1');
    form.append('image_count', String(imageCount));
  } else {
    aiStatus.textContent = 'Preparando as imagens…';
    (await attachments.preparedFiles()).forEach((file) => form.append('images', file));
    aiStatus.textContent = `Analisando a história e ${imageCount === 1 ? '1 imagem' : `${imageCount} imagens`}…`;
  }
  return { method: 'POST', body: form };
}

async function readJson(response) {
  try {
    return await response.json();
  } catch (error) {
    return { error: response.status === 413 ? 'O envio ultrapassa o limite permitido. Use menos imagens ou imagens menores.' : 'Resposta inesperada do servidor.' };
  }
}

function handleFailure(result, status) {
  aiStatus.textContent = result.error || 'Não foi possível calcular.';
  if (result.code === 'invalid_upload' && Array.isArray(result.files)) {
    attachments.showErrors(result.files.map((file) => (file.name ? `${file.name}: ${file.reason}` : file.reason)));
  }
  if (result.can_retry || result.can_text_only || result.can_use_local || status >= 500) {
    failureActions.hidden = false;
    retryButton.hidden = result.can_retry === false;
    textOnlyButton.hidden = result.can_text_only === false;
    useLocalButton.hidden = !result.can_use_local;
    (useLocalButton.hidden ? retryButton : useLocalButton).focus();
  }
}

function statusMessage(result) {
  const analysis = result.analysis;
  if (analysis.mode === 'local_visual') {
    return `Cálculo local concluído com o texto e ${analysis.images.analyzed} de ${analysis.images.attached} telas revisadas. Nenhum dado saiu deste servidor.`;
  }
  if (analysis.mode === 'multimodal') {
    return `Análise multimodal concluída: texto e ${analysis.images.analyzed} de ${analysis.images.attached} imagens. Revise as justificativas antes de usar a estimativa.`;
  }
  const base = result.source === 'ia'
    ? 'Cálculo concluído pela IA, somente com o texto.'
    : 'Cálculo local concluído (análise por regras da matriz BCP), somente com o texto.';
  const ignored = analysis.images.ignored ? ' As imagens anexadas não foram analisadas.' : '';
  return `${base}${ignored} Revise as justificativas antes de usar a estimativa.`;
}

function setBusy(busy, message) {
  classifyButton.disabled = busy;
  retryButton.disabled = busy;
  textOnlyButton.disabled = busy;
  classifyButton.classList.toggle('is-busy', busy);
  buttonLabel.textContent = busy ? 'Analisando…' : 'Calcular BCP';
  analysisSection.setAttribute('aria-busy', String(busy));
  useLocalButton.disabled = busy;
  reviewConfirm.disabled = busy;
  reviewConfirm.classList.toggle('is-busy', busy);
  modeInputs.forEach((input) => { input.disabled = busy || (input.value === 'inteligente' && !aiAvailable); });
  review.setDisabled(busy);
  attachments.setDisabled(busy);
  if (message) aiStatus.textContent = message;
}

function renderAnalysis(analysis) {
  renderObjective(analysis.objective);
  renderSummary(analysis);
  renderMeta(analysis);
  CATEGORIES.forEach((key) => renderDimension(key, analysis.dimensions[key]));
  renderTechnicalDetails(analysis);
  renderVisualEvidence(analysis);
  factorLegend.hidden = false;
  analysisDetails.hidden = false;
  analysisDetails.open = false;
}

function markObjectiveStale() {
  if (storyObjective.hidden || storyObjective.classList.contains('is-stale')) return;
  storyObjective.classList.add('is-stale');
  storyObjectiveSource.textContent = 'A descrição mudou depois do cálculo. Clique em Calcular BCP para atualizar o objetivo.';
}

function renderObjective(objective) {
  storyObjective.hidden = !objective;
  storyObjective.classList.remove('is-stale');
  if (!objective) return;
  storyObjectiveText.textContent = objective.text;
  storyObjective.classList.toggle('is-section', objective.kind === 'secao');
  const rows = [
    ['Para quem', objective.persona],
    ['Benefício', objective.benefit],
    ['Escopo identificado', objective.scope.length ? objective.scope.join('; ') : null],
  ].filter(([, value]) => value);
  storyObjectiveDetails.innerHTML = rows.map(([label, value]) => `<dt>${label}</dt><dd>${escapeHtml(value)}</dd>`).join('');
  storyObjectiveDetails.hidden = rows.length === 0;
  storyObjectiveSource.textContent = objective.kind === 'secao'
    ? objective.source
    : `${objective.source} Revise se a interpretação não refletir a história.`;
}

function showSplitSuggestion(suggestion) {
  if (!suggestion || !suggestion.recommended) return;
  splitReasons.innerHTML = suggestion.reasons.map((item) => `<li>${escapeHtml(item)}</li>`).join('');
  splitHow.innerHTML = suggestion.how.map((item) => `<li>${escapeHtml(item)}</li>`).join('');
  splitHow.hidden = suggestion.how.length === 0;
  splitHow.previousElementSibling.hidden = suggestion.how.length === 0;
  splitDialog.showModal();
  document.querySelector('#split-dialog-close').focus();
}

document.querySelector('#split-dialog-close').addEventListener('click', () => splitDialog.close());
// Fecha só ao clicar no fundo escurecido: o diálogo tem margem interna, então event.target sozinho não basta.
splitDialog.addEventListener('click', (event) => {
  const box = splitDialog.getBoundingClientRect();
  const outside = event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom;
  if (event.target === splitDialog && outside) splitDialog.close();
});

function renderMeta(analysis) {
  const visual = analysis.visual;
  visualSummary.hidden = !visual;
  if (visual) {
    visualContribution.textContent = visual.contribution;
    visualElements.innerHTML = visual.interface_elements.length
      ? visual.interface_elements.map((element) => `<li class="${element.in_scope ? '' : 'out-of-scope'}">${escapeHtml(element.name)}
          <small>${element.screens.map((screen) => `Tela ${screen}`).join(', ')}${element.in_scope ? '' : ' · fora do escopo'}</small></li>`).join('')
      : `<li class="muted">${analysis.mode === 'local_visual' ? 'Nenhum elemento confirmado nas telas.' : 'Nenhum elemento de interface identificado nas imagens.'}</li>`;
  }

  humanReview.hidden = analysis.human_review.length === 0;
  humanReviewList.innerHTML = analysis.human_review.map((item) => `<li>${escapeHtml(item)}</li>`).join('');

  const limitations = (visual && visual.limitations) || [];
  visualLimitations.hidden = limitations.length === 0;
  visualLimitationsList.innerHTML = limitations.map((item) => `<li>${escapeHtml(item)}</li>`).join('');
  analysisMeta.hidden = visualSummary.hidden && humanReview.hidden && visualLimitations.hidden;
}

function renderVisualEvidence(analysis) {
  const visual = analysis.visual;
  visualDetails.hidden = !visual;
  visualDetails.open = false;
  if (!visual) {
    visualEvidence.innerHTML = '';
    return;
  }
  const local = analysis.mode === 'local_visual';
  const intro = local
    ? 'Elementos sugeridos pela análise local e revisados por você. Só os confirmados, fora de telas de contexto, entraram no cálculo.'
    : `Confiança informada pela IA: <b>${escapeHtml(visual.confidence_label)}</b>. Elementos marcados como fora do escopo aparecem nas telas, mas não pesaram na classificação.`;
  visualEvidence.innerHTML = `
    <p class="technical-note">${intro}</p>
    ${visual.screens.map((screen) => {
      const snapshot = screenSnapshot[screen.index - 1];
      const name = snapshot ? snapshot.name : `Tela ${screen.index}`;
      const thumb = snapshot ? `<img src="${snapshot.url}" alt="Tela ${screen.index}: ${escapeHtml(name)}">` : '';
      if (screen.status !== 'analisada' && !(local && screen.elements.length)) {
        return `<section class="screen-evidence not-analyzed">${thumb}<div>
          <h4>Tela ${screen.index} <span class="screen-kind warning">Não analisada</span></h4>
          <p class="muted">${escapeHtml(name)}</p>
          <p>${local ? 'A análise local não conseguiu ler esta imagem.' : 'A IA não retornou a análise desta imagem.'} Ela não influenciou a classificação.</p>
          ${screen.notes ? `<p class="screen-notes">${escapeHtml(screen.notes)}</p>` : ''}</div></section>`;
      }
      const byDimension = CATEGORIES.map((key) => {
        const elements = screen.elements.filter((element) => element.dimension === key);
        if (!elements.length) return '';
        return `<dt>${DIMENSION_LABELS[key]}</dt><dd><ul>${elements.map((element) => {
          const chip = local
            ? `<span class="factor-type ${element.status === 'confirmado' ? 'factor-fato' : 'factor-inferencia'}">${element.status === 'confirmado' ? 'Confirmado' : 'Descartado'}</span>`
            : `<span class="factor-type factor-${element.type}">${FACTOR_LABELS[element.type]}</span>`;
          const note = local
            ? `${element.dynamic ? ' <small class="muted">(dinâmico)</small>' : ''}`
            : (element.in_scope ? '' : ' <small class="muted">(fora do escopo)</small>');
          return `<li class="${local && element.status === 'descartado' ? 'is-discarded' : ''}">${chip} ${escapeHtml(element.name)}${note}</li>`;
        }).join('')}</ul></dd>`;
      }).join('');
      return `<section class="screen-evidence">${thumb}<div>
        <h4>Tela ${screen.index} <span class="screen-kind">${escapeHtml(screen.kind_label)}</span></h4>
        <p class="muted">${escapeHtml(name)}</p>
        ${screen.summary ? `<p>${escapeHtml(screen.summary)}</p>` : ''}
        ${byDimension ? `<dl>${byDimension}</dl>` : '<p class="muted">Nenhum elemento identificado.</p>'}
        ${screen.notes ? `<p class="screen-notes">${escapeHtml(screen.notes)}</p>` : ''}
      </div></section>`;
    }).join('')}`;
}

function renderSummary(analysis) {
  const { summary: data, dimensions } = analysis;
  summary.hidden = false;
  currentTotal.textContent = data.total;

  const mains = data.main_dimensions;
  summaryMain.textContent = mains.length === CATEGORIES.length
    ? 'Distribuída igualmente'
    : joinNames(mains.map((key) => dimensions[key].label));
  summaryText.textContent = data.text;

  const parts = CATEGORIES.map((key) => `${dimensions[key].label} ${data.distribution[key]}%`);
  distributionBar.setAttribute('aria-label', `Distribuição da pontuação: ${parts.join(', ')}`);
  distributionBar.innerHTML = CATEGORIES.map((key) => {
    const percent = data.distribution[key];
    return `<span class="bar-segment dim-${key}" style="width:${percent}%">${percent >= 12 ? `${percent}%` : ''}</span>`;
  }).join('');

  distributionLegend.innerHTML = CATEGORIES.map((key) => {
    const dimension = dimensions[key];
    return `<li><span class="swatch dim-${key}" aria-hidden="true"></span>${escapeHtml(dimension.label)}
      <b>${data.distribution[key]}%</b><small>${dimension.size} · ${dimension.points} BCP</small></li>`;
  }).join('');
}

function renderDimension(key, dimension) {
  const container = document.querySelector(`.dimension[data-category="${key}"] .dimension-result`);
  container.hidden = false;

  const factors = dimension.factors.length
    ? `<p class="block-title">Principais fatores</p>
       <ul class="factors">${dimension.factors.map(renderFactor).join('')}</ul>`
    : '';

  container.innerHTML = `
    <div class="dimension-score">
      <span class="size-badge dim-${key}" aria-label="Tamanho ${dimension.size}">${dimension.size}</span>
      <div><strong>${dimension.points} BCP</strong><span>${escapeHtml(dimension.level)}</span></div>
    </div>
    <p class="dimension-justification${dimension.no_evidence ? ' no-evidence' : ''}">${escapeHtml(dimension.justification)}</p>
    ${factors}
    <p class="dimension-criterion"><span class="block-title">Critério BCP · ${dimension.size}</span>${escapeHtml(dimension.criterion)}</p>`;
}

function renderFactor(factor) {
  const snippet = factor.trecho ? `<q>${escapeHtml(factor.trecho)}</q>` : '';
  const source = factor.fonte ? `<span class="factor-source">${escapeHtml(factor.fonte)}</span>` : '';
  return `<li>
    <span class="factor-type factor-${factor.tipo}">${FACTOR_LABELS[factor.tipo] || 'Indício'}</span>
    <span class="factor-text">${escapeHtml(factor.descricao)}${source}${snippet}</span>
  </li>`;
}

function renderTechnicalDetails(analysis) {
  technicalDetails.innerHTML = `
    <p class="technical-note">As palavras-chave são termos encontrados no texto. Os números dos indicadores contam ocorrências de termos, não a quantidade real de regras, telas ou integrações.</p>
    ${CATEGORIES.map((key) => {
      const dimension = analysis.dimensions[key];
      const tech = dimension.technical;
      const keywords = tech.keywords.length
        ? tech.keywords.map((keyword) => `<code>${escapeHtml(keyword)}</code>`).join(' ')
        : '<span class="muted">Nenhuma (motor de IA ou sem termos encontrados)</span>';
      const indicators = tech.indicators.length
        ? `<ul>${tech.indicators.map((item) => `<li>${escapeHtml(item.name)}: <b>${escapeHtml(String(item.value))}</b></li>`).join('')}</ul>`
        : '<span class="muted">Não se aplica</span>';
      const evidence = tech.evidence.length
        ? `<ul>${tech.evidence.map((snippet) => `<li><q>${escapeHtml(snippet)}</q></li>`).join('')}</ul>`
        : '<span class="muted">Nenhum trecho identificado</span>';
      return `<section class="technical-dimension">
        <h4><span class="swatch dim-${key}" aria-hidden="true"></span>${escapeHtml(dimension.label)} · ${dimension.size}</h4>
        <dl>
          <dt>Motor</dt><dd>${escapeHtml(tech.engine_label)}</dd>
          ${tech.rule ? `<dt>Regra aplicada</dt><dd>${escapeHtml(tech.rule)}</dd>` : ''}
          <dt>Indicadores</dt><dd>${indicators}</dd>
          <dt>Palavras-chave</dt><dd class="keywords">${keywords}</dd>
          <dt>Critério da matriz BCP</dt><dd>${escapeHtml(dimension.criterion)}</dd>
          <dt>Evidências da história</dt><dd>${evidence}</dd>
          <dt>Justificativa técnica</dt><dd>${escapeHtml(tech.justification)}</dd>
        </dl>
      </section>`;
    }).join('')}`;
}

function renderHistory() {
  history.innerHTML = stories.map((story) => `
    <article class="history-item">
      <div class="history-body">
        <strong class="history-title">${escapeHtml(story.name)}</strong>
        <small>${story.values.business_rules} + ${story.values.interface_elements} + ${story.values.boundaries} BCP nas dimensões</small>
        ${specialtyLine(story.distribution)}
      </div>
      <strong class="history-score">${story.total} BCP</strong>
    </article>
  `).join('');
}

function specialtyLine(state) {
  if (!state) return '';
  const data = state.validated || state.calculated;
  const [backend, frontend] = data.specialties;
  const number = (value) => Number(value).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const undetermined = data.undetermined.tenths ? ` · A definir ${number(data.undetermined.points)}` : '';
  return `<small class="history-specialty">Back-end ${number(backend.points)} · Front-end ${number(frontend.points)}${undetermined} BCP${state.validated ? ' · <b>validado</b>' : ''}</small>`;
}

// Título da história = primeira linha preenchida da descrição, inteira (sem cortes nem reticências).
function storyTitle(story) {
  return story.split(/\r?\n/).map((line) => line.trim()).find((line) => line) || story.trim();
}

function joinNames(names) {
  return names.length === 1 ? names[0] : `${names.slice(0, -1).join(', ')} e ${names[names.length - 1]}`;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>'"]/g, (character) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[character]));
}

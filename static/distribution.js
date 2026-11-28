// Seção "Distribuição da complexidade por especialidade": exibição, validação pela Engenharia, trilha e exportação.
(() => {
  const DIMENSIONS = ['business_rules', 'interface_elements', 'boundaries'];
  const $ = (selector) => document.querySelector(selector);
  const section = $('#specialty');
  const status = $('#specialty-status');
  const cards = $('#specialty-cards');
  const bar = $('#specialty-bar');
  const legend = $('#specialty-legend');
  const justification = $('#specialty-justification');
  const rows = $('#specialty-rows');
  const foot = $('#specialty-foot');
  const highlights = $('#specialty-highlights');
  const review = $('#specialty-review');
  const reviewList = $('#specialty-review-list');
  const disclaimer = $('#specialty-disclaimer');
  const memory = $('#specialty-memory');
  const memoryBody = $('#specialty-memory-body');

  let state = null;

  const fmt = (value) => Number(value).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const escapeHtml = (value) => String(value).replace(/[&<>'"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[c]));
  const current = () => state.validated || state.calculated;

  function render(distribution, context) {
    state = { calculated: distribution, validated: null, trail: [], title: context.title, sizes: context.sizes };
    section.hidden = false;
    memory.open = false;
    draw();
    return state;
  }

  function draw() {
    const data = current();
    const calc = state.calculated;
    const [backend, frontend] = data.specialties;
    const [calcBackend, calcFrontend] = calc.specialties;
    const validated = Boolean(state.validated);
    const last = state.trail[state.trail.length - 1];

    status.innerHTML = validated
      ? `<span class="badge-validated">Validado pela Engenharia</span> em ${escapeHtml(new Date(last.timestamp).toLocaleString('pt-BR'))}${last.responsible ? ` por ${escapeHtml(last.responsible)}` : ''}`
      : 'Calculado automaticamente a partir das evidências da história';

    const card = (title, points, percent, calcPoints, calcPercent, cls) => `
      <div class="specialty-card ${cls}">
        <p class="block-title">${title}</p>
        <p class="specialty-points">${fmt(points)} <small>BCP</small></p>
        ${percent === null ? '' : `<p class="specialty-percent">${percent}%</p>`}
        ${validated && calcPoints !== null && calcPoints !== points ? `<p class="specialty-calc">Calculado: ${fmt(calcPoints)} BCP (${calcPercent}%)</p>` : ''}
      </div>`;
    cards.innerHTML = card('Total da história', data.total, null, null, null, 'is-total')
      + card('Back-end', backend.points, backend.percent, calcBackend.points, calcBackend.percent, 'is-backend')
      + card('Front-end', frontend.points, frontend.percent, calcFrontend.points, calcFrontend.percent, 'is-frontend')
      + (data.undetermined.tenths ? card('A definir', data.undetermined.points, data.undetermined.percent, null, null, 'is-undetermined') : '');

    const parts = [['backend', 'Back-end', backend], ['frontend', 'Front-end', frontend], ['undetermined', 'A definir', data.undetermined]]
      .filter(([, , item]) => item.tenths > 0);
    bar.setAttribute('aria-label', `Distribuição: ${parts.map(([, label, item]) => `${label} ${item.percent}%`).join(', ')}`);
    bar.innerHTML = parts.map(([id, , item]) => `<span class="bar-segment spec-${id}" style="width:${item.percent}%">${item.percent >= 10 ? `${item.percent}%` : ''}</span>`).join('');
    legend.innerHTML = parts.map(([id, label, item]) => `<li><span class="swatch spec-${id}" aria-hidden="true"></span>${label} <b>${item.percent}%</b><small>${fmt(item.points)} BCP</small></li>`).join('');

    justification.textContent = validated ? `${data.justification} (após validação)` : data.justification;

    const calcByDimension = Object.fromEntries(calc.dimensions.map((d) => [d.dimension, d]));
    rows.innerHTML = data.dimensions.map((d) => {
      const original = calcByDimension[d.dimension];
      const changed = validated && (original.backend_tenths !== d.backend_tenths || original.undetermined_tenths !== d.undetermined_tenths);
      const was = (value) => (changed ? ` <small class="muted">(era ${fmt(value)})</small>` : '');
      const source = d.basis === 'calculado' ? original : d;  // dimensão não ajustada: mostra a base do cálculo original
      const base = source.basis === 'evidencia'
        ? escapeHtml(source.responsibilities.map((r) => r.label.toLowerCase()).join(', '))
        : escapeHtml(source.basis_label);
      return `<tr>
        <th scope="row">${escapeHtml(d.label)} <small class="muted">${escapeHtml(original.size || '')}</small></th>
        <td>${d.points}</td>
        <td>${fmt(d.backend)}${was(original.backend)}</td>
        <td>${fmt(d.frontend)}${was(original.frontend)}</td>
        <td>${d.undetermined ? fmt(d.undetermined) : '—'}</td>
        <td class="basis">${base}</td>
      </tr>`;
    }).join('');
    foot.innerHTML = `<tr><th scope="row">Total</th><td>${data.total}</td><td>${fmt(backend.points)}</td><td>${fmt(frontend.points)}</td><td>${data.undetermined.tenths ? fmt(data.undetermined.points) : '—'}</td><td></td></tr>`;

    const list = (items) => (items.length ? `<ul>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>` : '<p class="muted">Nenhuma responsabilidade identificada.</p>');
    highlights.innerHTML = `
      <div class="spec-column is-backend"><p class="block-title">Principais responsabilidades — Back-end</p>${list(calc.highlights.backend)}</div>
      <div class="spec-column is-frontend"><p class="block-title">Principais responsabilidades — Front-end</p>${list(calc.highlights.frontend)}</div>`;

    review.hidden = validated || calc.human_review.length === 0;
    reviewList.innerHTML = calc.human_review.map((item) => `<li>${escapeHtml(item)}</li>`).join('');
    disclaimer.textContent = calc.disclaimer;

    drawMemory();
  }

  function drawMemory() {
    const calc = state.calculated;
    const m = calc.memory;
    memoryBody.innerHTML = `
      <p class="technical-note">Catálogo de responsabilidades versão <b>${escapeHtml(calc.catalog_version)}</b>. Mesmas evidências produzem sempre o mesmo resultado.</p>
      <h4>Fórmulas</h4>
      <ul>${m.formulas.map((f) => `<li>${escapeHtml(f)}</li>`).join('')}</ul>
      <h4>Cálculo desta história</h4>
      ${calc.dimensions.map((d) => `<div class="memory-dimension">
        <p><b>${escapeHtml(d.label)}</b> — ${d.points} BCP · ${escapeHtml(d.basis_label)}</p>
        ${d.responsibilities.length ? `<table class="memory-table"><thead><tr><th scope="col">Responsabilidade</th><th scope="col">Força</th><th scope="col">Peso Back-end aplicado</th><th scope="col">Fontes</th><th scope="col">Evidências</th></tr></thead><tbody>
          ${d.responsibilities.map((r) => `<tr><td>${escapeHtml(r.label)}</td><td>${fmt(r.strength)}</td><td>${Number(r.applied_backend_weight).toFixed(2).replace('.', ',')}${r.applied_backend_weight !== r.catalog_backend_weight ? ` <small class="muted">(catálogo ${Number(r.catalog_backend_weight).toFixed(2).replace('.', ',')})</small>` : ''}</td><td>${escapeHtml(r.sources.join(', '))}</td><td>${r.evidence.map((e) => `<q>${escapeHtml(e)}</q>`).join(' ')}</td></tr>`).join('')}
        </tbody></table>` : ''}
        <p class="formula">${escapeHtml(d.formula)}</p>
      </div>`).join('')}
      <h4>Critérios (pesos do catálogo)</h4>
      <table class="memory-table"><thead><tr><th scope="col">Dimensão</th><th scope="col">Responsabilidade</th><th scope="col">Back-end</th><th scope="col">Front-end</th><th scope="col">Fundamento</th></tr></thead><tbody>
        ${m.criteria.map((c) => `<tr><td>${escapeHtml(c.dimension)}</td><td>${escapeHtml(c.label)}</td><td>${Math.round(c.backend * 100)}%</td><td>${Math.round(c.frontend * 100)}%</td><td>${escapeHtml(c.rationale)}</td></tr>`).join('')}
      </tbody></table>
      <h4>Limitações</h4>
      <ul>${m.limitations.map((l) => `<li>${escapeHtml(l)}</li>`).join('')}</ul>`;
  }

  window.BcpDistribution = { render, state: () => state, dimensions: DIMENSIONS };
})();

// Painel "Revise os elementos identificados" (modo local com imagens).
// Mostra as sugestões da análise local e devolve a revisão do usuário para o cálculo.
(() => {
  const TYPES = {
    input: 'Campo', button: 'Botão', checkbox: 'Caixa de seleção', table: 'Tabela', list: 'Lista',
    card: 'Card', modal: 'Modal', message: 'Mensagem', link: 'Link', other: 'Outro',
  };
  const KINDS = { alteracao: 'Alteração em tela existente', nova: 'Tela nova', contexto: 'Apenas contexto' };
  const CONFIDENCE = { alta: 'confiança alta', media: 'confiança média', baixa: 'confiança baixa' };
  const ORIGIN = { geometria: 'pelo desenho', texto: 'pelo texto', 'geometria+texto': 'pelo desenho e texto' };

  const panel = document.querySelector('#review-panel');
  const container = document.querySelector('#review-screens');
  const limitationsList = document.querySelector('#review-limitations');
  let screens = [];
  let nextId = 1;

  container.addEventListener('click', (event) => {
    const add = event.target.closest('[data-add-element]');
    if (add) {
      const screen = screens.find((item) => item.index === Number(add.dataset.addElement));
      const element = { id: `novo-${nextId}`, type: 'input', label: '', include: true, dynamic: false, added: true, hints: [] };
      nextId += 1;
      screen.elements.push(element);
      renderScreen(screen);
      container.querySelector(`[data-element="${element.id}"] input[type="text"]`).focus();
      return;
    }
    const remove = event.target.closest('[data-remove-element]');
    if (remove) {
      const screen = screens.find((item) => item.index === Number(remove.dataset.screen));
      screen.elements = screen.elements.filter((element) => element.id !== remove.dataset.removeElement);
      renderScreen(screen);
    }
  });

  container.addEventListener('change', (event) => sync(event.target));
  container.addEventListener('input', (event) => {
    if (event.target.matches('input[type="text"]')) sync(event.target);
  });

  function sync(target) {
    const screenNode = target.closest('[data-screen-index]');
    if (!screenNode) return;
    const screen = screens.find((item) => item.index === Number(screenNode.dataset.screenIndex));
    if (target.matches('[data-kind]')) {
      screen.kind = target.value;
      screenNode.classList.toggle('is-context', screen.kind === 'contexto');
      return;
    }
    const row = target.closest('[data-element]');
    if (!row) return;
    const element = screen.elements.find((item) => item.id === row.dataset.element);
    if (target.matches('[data-field="include"]')) {
      element.include = target.checked;
      row.classList.toggle('is-excluded', !target.checked);
    }
    if (target.matches('[data-field="dynamic"]')) element.dynamic = target.checked;
    if (target.matches('[data-field="type"]')) element.type = target.value;
    if (target.matches('[data-field="label"]')) element.label = target.value.slice(0, 80);
  }

  function show(result, snapshot) {
    screens = result.screens.map((screen) => ({
      index: screen.index,
      status: screen.status,
      kind: 'alteracao',
      texts: screen.texts,
      hints: screen.hints,
      limitations: screen.limitations,
      name: snapshot[screen.index - 1] ? snapshot[screen.index - 1].name : `Tela ${screen.index}`,
      url: snapshot[screen.index - 1] ? snapshot[screen.index - 1].url : '',
      elements: screen.elements.map((element) => ({
        ...element,
        include: element.confidence !== 'baixa',
        dynamic: false,
        added: false,
      })),
    }));
    limitationsList.innerHTML = result.limitations.map((item) => `<li>${escapeHtml(item)}</li>`).join('');
    container.innerHTML = screens.map((screen) => `<fieldset class="review-screen" data-screen-index="${screen.index}"></fieldset>`).join('');
    screens.forEach(renderScreen);
    panel.hidden = false;
    panel.querySelector('h3').setAttribute('tabindex', '-1');
    panel.querySelector('h3').focus();
  }

  function renderScreen(screen) {
    const node = container.querySelector(`[data-screen-index="${screen.index}"]`);
    node.classList.toggle('is-context', screen.kind === 'contexto');
    const kindOptions = Object.entries(KINDS)
      .map(([value, label]) => `<option value="${value}"${value === screen.kind ? ' selected' : ''}>${label}</option>`).join('');
    const texts = screen.texts.length
      ? `<details class="review-texts"><summary>Textos lidos na tela (${screen.texts.length})</summary>
          <p>${screen.texts.map((text) => `<span class="${text.score < 0.8 ? 'low-score' : ''}">${escapeHtml(text.text)}</span>`).join(' · ')}</p></details>`
      : '';
    const notes = [...screen.limitations, ...screen.hints];
    node.innerHTML = `
      <legend class="visually-hidden">Tela ${screen.index}</legend>
      <div class="review-screen-head">
        ${screen.url ? `<img src="${screen.url}" alt="Tela ${screen.index}: ${escapeHtml(screen.name)}">` : ''}
        <div>
          <h4>Tela ${screen.index} <small>${escapeHtml(screen.name)}</small></h4>
          <label class="review-kind">Esta tela é
            <select data-kind>${kindOptions}</select>
          </label>
          ${screen.status !== 'analisada' ? '<p class="review-warning">Não foi possível analisar esta tela automaticamente.</p>' : ''}
          ${notes.length ? `<ul class="review-notes">${notes.map((note) => `<li>${escapeHtml(note)}</li>`).join('')}</ul>` : ''}
          ${texts}
        </div>
      </div>
      ${screen.elements.length ? `<ul class="review-elements">${screen.elements.map((element) => renderElement(screen, element)).join('')}</ul>`
        : '<p class="muted review-empty">Nenhum elemento sugerido. Adicione os que fazem parte da história.</p>'}
      <button type="button" class="link-button review-add" data-add-element="${screen.index}">+ Adicionar elemento</button>`;
  }

  function renderElement(screen, element) {
    const typeOptions = Object.entries(TYPES)
      .map(([value, label]) => `<option value="${value}"${value === element.type ? ' selected' : ''}>${label}</option>`).join('');
    const badges = [];
    if (element.added) badges.push('<span class="badge">adicionado por você</span>');
    else {
      badges.push(`<span class="badge confidence-${element.confidence}">${CONFIDENCE[element.confidence] || ''}</span>`);
      badges.push(`<span class="badge">${ORIGIN[element.origin] || ''}</span>`);
    }
    if (element.mentioned_in_story) badges.push('<span class="badge badge-info">já citado na história</span>');
    else if (element.type_in_story) badges.push('<span class="badge badge-info" title="O texto já menciona este tipo de elemento; o cálculo usa o maior valor entre texto e telas, sem somar em dobro.">tipo citado na história</span>');
    if (element.also_in && element.also_in.length) badges.push(`<span class="badge badge-info">também na ${element.also_in.map((i) => `Tela ${i}`).join(', ')}</span>`);
    (element.hints || []).forEach((hint) => badges.push(`<span class="badge badge-hint">${escapeHtml(hint)}</span>`));
    const id = `${element.id}`;
    return `<li class="review-element${element.include ? '' : ' is-excluded'}" data-element="${escapeHtml(id)}">
      <label class="check"><input type="checkbox" data-field="include"${element.include ? ' checked' : ''}> Considerar</label>
      <select data-field="type" aria-label="Tipo do elemento">${typeOptions}</select>
      <input type="text" data-field="label" value="${escapeHtml(element.label || '')}" maxlength="80" placeholder="Rótulo (opcional)" aria-label="Rótulo do elemento">
      <label class="check"><input type="checkbox" data-field="dynamic"${element.dynamic ? ' checked' : ''}> Dinâmico</label>
      ${element.added ? `<button type="button" class="link-button danger" data-remove-element="${escapeHtml(id)}" data-screen="${screen.index}" aria-label="Remover elemento adicionado">Remover</button>` : ''}
      <div class="badges">${badges.join('')}</div>
    </li>`;
  }

  function getReview() {
    return {
      screens: screens.map((screen) => ({
        index: screen.index,
        kind: screen.kind,
        status: screen.status,
        hints: screen.hints,
        limitations: screen.limitations,
        elements: screen.elements.map((element) => ({
          type: element.type,
          label: element.label,
          include: element.include,
          dynamic: element.dynamic,
          hints: element.hints || [],
        })),
      })),
    };
  }

  function hide() {
    panel.hidden = true;
    screens = [];
    container.innerHTML = '';
  }

  function setDisabled(value) {
    panel.querySelectorAll('input, select, button').forEach((control) => { control.disabled = value; });
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>'"]/g, (character) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[character]));
  }

  window.BcpReview = { show, hide, getReview, setDisabled, isOpen: () => !panel.hidden, count: () => screens.length };
})();

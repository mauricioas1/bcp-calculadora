// Área "Telas e protótipos": seleção, validação, miniaturas, ampliar/substituir/remover e
// preparo das imagens para envio (redução no navegador, que também remove metadados EXIF).
(() => {
  const ACCEPTED_TYPES = { 'image/png': 'PNG', 'image/jpeg': 'JPG', 'image/webp': 'WEBP' };
  const ACCEPTED_EXTENSIONS = ['png', 'jpg', 'jpeg', 'webp'];
  const MAX_SIDE = 1600;
  const QUALITY = 0.85;

  const config = { maxImages: 6, maxImageMb: 5 };
  let items = [];
  let replaceTarget = null;
  let nextId = 1;
  let disabled = false;

  const input = document.querySelector('#image-input');
  const replaceInput = document.querySelector('#replace-input');
  const dropzone = document.querySelector('#dropzone');
  const list = document.querySelector('#attachments-list');
  const counter = document.querySelector('#attachments-counter');
  const errors = document.querySelector('#attachments-errors');
  const removeAll = document.querySelector('#remove-all');
  const maxImageMbLabel = document.querySelector('#max-image-mb');
  const dialog = document.querySelector('#image-dialog');
  const dialogTitle = document.querySelector('#image-dialog-title');
  const dialogImage = document.querySelector('#image-dialog-img');
  const dialogClose = document.querySelector('#image-dialog-close');

  fetch('/api/options')
    .then((response) => response.json())
    .then((options) => {
      if (!options.upload) return;
      config.maxImages = options.upload.max_images;
      config.maxImageMb = options.upload.max_image_mb;
      render();
    })
    .catch(() => {});

  input.addEventListener('change', () => {
    addFiles(input.files);
    input.value = '';
  });

  replaceInput.addEventListener('change', async () => {
    const file = replaceInput.files[0];
    replaceInput.value = '';
    if (!file || replaceTarget === null) return;
    const item = items.find((entry) => entry.id === replaceTarget);
    replaceTarget = null;
    if (!item) return;
    const problem = await validate(file);
    if (problem) {
      showErrors([`${file.name}: ${problem}`]);
      return;
    }
    URL.revokeObjectURL(item.url);
    Object.assign(item, { file, url: URL.createObjectURL(file) });
    showErrors([]);
    render();
    changed();
  });

  ['dragenter', 'dragover'].forEach((type) => dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    if (!disabled) dropzone.classList.add('is-dragging');
  }));
  ['dragleave', 'drop'].forEach((type) => dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    dropzone.classList.remove('is-dragging');
  }));
  dropzone.addEventListener('drop', (event) => {
    if (!disabled) addFiles(event.dataTransfer.files);
  });
  // O <label> já abre o seletor com clique; com teclado, Enter/Espaço no input fazem o mesmo.

  removeAll.addEventListener('click', () => {
    items.forEach((item) => URL.revokeObjectURL(item.url));
    items = [];
    showErrors([]);
    render();
    changed();
    input.focus();
  });

  list.addEventListener('click', (event) => {
    const button = event.target.closest('button[data-action]');
    if (!button || disabled) return;
    const id = Number(button.closest('li').dataset.id);
    const index = items.findIndex((item) => item.id === id);
    if (index < 0) return;
    if (button.dataset.action === 'view') openDialog(index);
    if (button.dataset.action === 'replace') {
      replaceTarget = id;
      replaceInput.click();
    }
    if (button.dataset.action === 'remove') {
      URL.revokeObjectURL(items[index].url);
      items.splice(index, 1);
      render();
      changed();
      const next = list.querySelectorAll('li button[data-action="remove"]')[Math.min(index, items.length - 1)];
      (next || input).focus();
    }
  });

  dialogClose.addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', (event) => {
    if (event.target === dialog) dialog.close();
  });

  async function addFiles(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length) return;
    const messages = [];
    const free = config.maxImages - items.length;
    if (files.length > free) {
      const refused = files.splice(Math.max(free, 0));
      messages.push(`Limite de ${config.maxImages} imagens por história. Não foram adicionadas: ${refused.map((file) => file.name).join(', ')}.`);
    }
    const before = items.length;
    for (const file of files) {
      const problem = await validate(file);
      if (problem) {
        messages.push(`${file.name}: ${problem}`);
      } else {
        items.push({ id: nextId, file, url: URL.createObjectURL(file) });
        nextId += 1;
      }
    }
    showErrors(messages);
    render();
    if (items.length !== before) changed();
  }

  // Avisa a página (ex.: painel de revisão) que o conjunto de imagens mudou.
  function changed() {
    document.dispatchEvent(new CustomEvent('attachments-changed'));
  }

  async function validate(file) {
    const extension = (file.name.split('.').pop() || '').toLowerCase();
    if (!(file.type in ACCEPTED_TYPES) && !ACCEPTED_EXTENSIONS.includes(extension)) {
      return 'formato não aceito. Use PNG, JPG ou WEBP.';
    }
    if (file.size === 0) return 'arquivo vazio.';
    if (file.size > config.maxImageMb * 1024 * 1024) return `acima do limite de ${formatMb(config.maxImageMb)} MB.`;
    const header = new Uint8Array(await file.slice(0, 12).arrayBuffer());
    if (!detectType(header)) return 'o conteúdo não é uma imagem PNG, JPG ou WEBP válida.';
    return '';
  }

  function detectType(bytes) {
    const starts = (...values) => values.every((value, index) => bytes[index] === value);
    if (starts(0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a)) return 'image/png';
    if (starts(0xff, 0xd8, 0xff)) return 'image/jpeg';
    const ascii = (from, to) => String.fromCharCode(...bytes.slice(from, to));
    if (ascii(0, 4) === 'RIFF' && ascii(8, 12) === 'WEBP') return 'image/webp';
    return '';
  }

  function render() {
    counter.textContent = `${items.length} de ${config.maxImages}`;
    maxImageMbLabel.textContent = formatMb(config.maxImageMb);
    removeAll.hidden = items.length === 0;
    const full = items.length >= config.maxImages;
    input.disabled = full || disabled;
    dropzone.classList.toggle('is-disabled', full || disabled);
    dropzone.setAttribute('aria-disabled', String(full || disabled));
    list.innerHTML = items.map((item, index) => {
      const label = `Tela ${index + 1}`;
      const name = escapeHtml(item.file.name);
      return `<li data-id="${item.id}">
        <img src="${item.url}" alt="${label}: ${name}">
        <div class="attachment-info">
          <strong>${label}</strong>
          <span class="attachment-name" title="${name}">${name}</span>
          <small>${formatSize(item.file.size)}</small>
        </div>
        <div class="attachment-actions">
          <button type="button" class="link-button" data-action="view" aria-label="Ampliar ${label}">Ampliar</button>
          <button type="button" class="link-button" data-action="replace" aria-label="Substituir ${label}">Substituir</button>
          <button type="button" class="link-button danger" data-action="remove" aria-label="Remover ${label}">Remover</button>
        </div>
      </li>`;
    }).join('');
  }

  function openDialog(index) {
    const item = items[index];
    dialogTitle.textContent = `Tela ${index + 1} — ${item.file.name}`;
    dialogImage.src = item.url;
    dialogImage.alt = `Tela ${index + 1}: ${item.file.name}`;
    dialog.showModal();
    dialogClose.focus();
  }

  function showErrors(messages) {
    errors.innerHTML = messages.length
      ? `<ul>${messages.map((message) => `<li>${escapeHtml(message)}</li>`).join('')}</ul>`
      : '';
  }

  // Redimensiona para no máximo MAX_SIDE px e recodifica (WEBP, ou JPEG se o navegador não gerar WEBP).
  async function prepare(file) {
    const bitmap = await createImageBitmap(file);
    const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const context = canvas.getContext('2d');
    context.fillStyle = '#ffffff';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    const toBlob = (type) => new Promise((resolve) => canvas.toBlob(resolve, type, QUALITY));
    let blob = await toBlob('image/webp');
    if (!blob || blob.type !== 'image/webp') blob = await toBlob('image/jpeg');
    if (!blob) throw new Error('falha ao preparar a imagem');
    return blob;
  }

  function formatMb(value) {
    return String(value).replace('.', ',');
  }

  function formatSize(bytes) {
    return bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1).replace('.', ',')} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>'"]/g, (character) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[character]));
  }

  window.BcpAttachments = {
    count: () => items.length,
    // Lista {label, name, url} usada para mostrar as evidências; URLs próprias, independentes da lista atual.
    snapshot: () => items.map((item, index) => ({ label: `Tela ${index + 1}`, name: item.file.name, url: URL.createObjectURL(item.file) })),
    // Prepara todas as imagens; se alguma falhar, nenhuma é enviada e o erro cita o arquivo.
    async preparedFiles() {
      const prepared = [];
      for (const [index, item] of items.entries()) {
        try {
          const blob = await prepare(item.file);
          const extension = blob.type === 'image/webp' ? 'webp' : 'jpg';
          prepared.push(new File([blob], `tela-${index + 1}.${extension}`, { type: blob.type }));
        } catch (error) {
          throw new Error(`Não foi possível ler a Tela ${index + 1} (${item.file.name}). Substitua ou remova essa imagem.`);
        }
      }
      return prepared;
    },
    setDisabled(value) {
      disabled = value;
      removeAll.disabled = value;
      render();
      list.querySelectorAll('button').forEach((button) => { button.disabled = value; });
    },
    showErrors,
  };
})();

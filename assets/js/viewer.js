// All links point directly to PDFs until a reader opens the viewer.
const dialog = document.querySelector('#pdf-viewer');
const shell = dialog.querySelector('.pdf-shell');
const stage = dialog.querySelector('.pdf-stage');
const sheet = dialog.querySelector('.pdf-sheet');
const message = dialog.querySelector('.pdf-message');
const number = dialog.querySelector('.pdf-paging input');
const notice = dialog.querySelector('.pdf-notice');
const button = action => dialog.querySelector('[data-command="' + action + '"]');
const vendor = '/vendor/pdfjs/';
let loading, pdf, rendering, page, zoom, gesture, resizeTimer, noticeTimer, deck;
let revision = 0;

function error() {
  message.textContent = 'This browser could not display the PDF. Use Download PDF to open it.';
}

async function draw() {
  if (!pdf) return;
  const current = ++revision;
  rendering?.cancel();
  try {
    const slide = await pdf.getPage(page);
    if (revision !== current) return;
    const original = slide.getViewport({ scale: 1 });
    const scale = zoom * Math.min(stage.clientWidth / original.width, stage.clientHeight / original.height);
    const width = original.width * scale, height = original.height * scale;
    // Bound canvas memory on phones and when zooming a large poster.
    const density = Math.min(devicePixelRatio || 1, 2, Math.sqrt(12000000 / (width * height)));
    const viewport = slide.getViewport({ scale: scale * density });
    const canvas = document.createElement('canvas');
    canvas.width = Math.ceil(viewport.width);
    canvas.height = Math.ceil(viewport.height);
    canvas.style.width = width + 'px';
    canvas.style.height = height + 'px';
    canvas.setAttribute('role', 'img');
    canvas.setAttribute('aria-label', pdf.numPages > 1 ? 'Slide ' + page + ' of ' + pdf.numPages : 'Poster');
    rendering = slide.render({ canvas, viewport });
    await rendering.promise;
    if (revision !== current) return;
    message.textContent = '';
    sheet.replaceChildren(canvas);
    stage.scrollTo((stage.scrollWidth - stage.clientWidth) / 2, (stage.scrollHeight - stage.clientHeight) / 2);
    slide.cleanup();
  } catch (err) {
    if (revision === current && err.name !== 'RenderingCancelledException') error();
  }
}

function go(to) {
  if (!pdf) return;
  page = Math.max(1, Math.min(Math.round(to || page || 1), pdf.numPages));
  number.value = page;
  button('previous').disabled = page === 1;
  button('next').disabled = page === pdf.numPages;
  draw();
}

function magnify(factor) {
  zoom = Math.max(1, Math.min(5, factor));
  button('smaller').disabled = zoom === 1;
  button('larger').disabled = zoom === 5;
  draw();
}

async function open(link, start = 1) {
  const current = ++revision;
  const url = link.href;
  deck = link.dataset.deck;
  button('share').disabled = true;
  dialog.querySelector('#pdf-title').textContent = link.dataset.title;
  dialog.querySelector('.pdf-download').href = url;
  dialog.querySelector('.pdf-paging').hidden = true;
  message.textContent = 'Opening PDF…';
  dialog.showModal();
  magnify(1);
  try {
    const library = await import(vendor + 'legacy/build/pdf.min.mjs');
    if (revision !== current) return;
    library.GlobalWorkerOptions.workerSrc = vendor + 'legacy/build/pdf.worker.min.mjs';
    loading = library.getDocument({
      url, cMapUrl: vendor + 'cmaps/', cMapPacked: true, standardFontDataUrl: vendor + 'standard_fonts/',
      wasmUrl: vendor + 'wasm/', iccUrl: vendor + 'iccs/'
    });
    const documentPDF = await loading.promise;
    if (revision !== current) return;
    pdf = documentPDF;
    dialog.querySelector('.pdf-paging').hidden = pdf.numPages === 1;
    dialog.querySelector('.pdf-total').textContent = '/ ' + pdf.numPages;
    number.max = pdf.numPages;
    button('share').disabled = false;
    go(start);
  } catch {
    if (revision === current) error();
  }
}

for (const link of document.querySelectorAll('a[data-deck]')) {
  link.addEventListener('click', event => {
    if (!dialog.showModal || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    open(link);
  });
}

button('previous').onclick = () => go(page - 1);
button('next').onclick = () => go(page + 1);
number.addEventListener('change', () => go(number.valueAsNumber));
number.addEventListener('focus', () => number.select());
button('smaller').onclick = () => magnify(zoom / 1.6);
button('larger').onclick = () => magnify(zoom * 1.6);
button('fit').onclick = () => magnify(1);
button('close').onclick = () => dialog.close();
button('share').onclick = async () => {
  const link = new URL('/presentations/', location.origin);
  link.searchParams.set('deck', deck);
  if (page > 1) link.searchParams.set('page', page);
  try {
    await navigator.clipboard.writeText(link.href);
    notice.textContent = 'Link copied';
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(() => notice.textContent = '', 2000);
  } catch {
    window.prompt('Copy the link to this slide', link.href);
  }
};
button('expand').onclick = async () => {
  if (document.fullscreenElement) return document.exitFullscreen();
  if (document.fullscreenEnabled) {
    try { await shell.requestFullscreen(); return; } catch { /* Fall back to viewport size. */ }
  }
  dialog.classList.toggle('expanded');
};
dialog.addEventListener('click', event => {
  if (event.target === dialog) dialog.close();
});
dialog.addEventListener('keydown', event => {
  if (event.target === number) {
    if (event.key === 'Enter') number.blur();
    return;
  }
  const keys = { ArrowLeft: page - 1, ArrowRight: page + 1, PageUp: page - 1, PageDown: page + 1,
    Home: 1, End: pdf?.numPages };
  if (Object.hasOwn(keys, event.key)) {
    event.preventDefault();
    go(keys[event.key]);
  }
});
stage.addEventListener('touchstart', event => {
  gesture = event.touches.length === 1 && zoom === 1 ? event.touches[0] : null;
}, { passive: true });
stage.addEventListener('touchend', event => {
  if (!gesture) return;
  const dx = event.changedTouches[0].clientX - gesture.clientX;
  const dy = event.changedTouches[0].clientY - gesture.clientY;
  if (Math.abs(dx) > Math.max(45, 2 * Math.abs(dy))) go(page + (dx < 0 ? 1 : -1));
  gesture = null;
});
new ResizeObserver(() => {
  clearTimeout(resizeTimer);
  if (pdf) resizeTimer = setTimeout(draw, 100);
}).observe(stage);
dialog.addEventListener('close', () => {
  ++revision;
  clearTimeout(resizeTimer);
  notice.textContent = '';
  if (new URLSearchParams(location.search).has('deck')) {
    const url = new URL(location.href);
    url.searchParams.delete('deck');
    url.searchParams.delete('page');
    history.replaceState(null, '', url);
  }
  if (document.fullscreenElement === shell) document.exitFullscreen();
  dialog.classList.remove('expanded');
  rendering?.cancel();
  loading?.destroy();
  loading = rendering = pdf = null;
  sheet.replaceChildren();
});

// Resolve shared links only against documents already listed on the page.
const query = new URLSearchParams(location.search);
const shared = [...document.querySelectorAll('a[data-deck]')].find(link => link.dataset.deck === query.get('deck'));
if (shared && dialog.showModal) open(shared, Number(query.get('page')));

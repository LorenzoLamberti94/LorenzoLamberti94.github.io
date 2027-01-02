// Prepare small first-page covers. Hugo publishes the original PDF from the submodule.
import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { createCanvas } from '@napi-rs/canvas';
import { getDocument } from 'pdfjs-dist/legacy/build/pdf.mjs';

const labels = JSON.parse(await readFile('scripts/presentations.json', 'utf8'));
const files = (await readdir('slides', { recursive: true }))
  .filter(file => /\.pdf$/i.test(file)).map(file => file.replaceAll('\\', '/')).sort();
if (!files.length) throw Error('Run git submodule update --init -- slides to load presentation PDFs.');

await mkdir('assets/presentation-covers', { recursive: true });
const entries = new Map();
const ids = new Set();
const vendor = 'node_modules/pdfjs-dist/';
for (const path of files) {
  const folder = path.includes('/') ? path.slice(0, path.lastIndexOf('/')) : path.replace(/\.pdf$/i, '');
  const year = folder.match(/^\d{4}/)?.[0] || '';
  const label = labels[folder] ?? {
    id: folder.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/-$/, ''),
    title: folder.replace(/^\d{4}[\s-]*/, ''), venue: ''
  };
  if (!entries.has(folder)) entries.set(folder, { ...label, year, files: [] });
  const item = entries.get(folder);
  const task = getDocument({
    url: 'slides/' + path, verbosity: 0, cMapPacked: true,
    standardFontDataUrl: vendor + 'standard_fonts/', cMapUrl: vendor + 'cmaps/',
    wasmUrl: vendor + 'wasm/', iccUrl: vendor + 'iccs/'
  });
  try {
    const pdf = await task.promise;
    const kind = pdf.numPages === 1 ? 'Poster' : 'Slides';
    const id = label.id + (kind === 'Poster' ? '-poster' : '');
    if (!/^[a-z0-9-]+$/.test(id) || ids.has(id)) {
      throw Error('Use a unique folder for each talk and a unique id in scripts/presentations.json: ' + path);
    }
    ids.add(id);
    const page = await pdf.getPage(1);
    const { width, height } = page.getViewport({ scale: 1 });
    const viewport = page.getViewport({ scale: 640 / Math.max(width, height) });
    const canvas = createCanvas(Math.ceil(viewport.width), Math.ceil(viewport.height));
    await page.render({ canvas, viewport }).promise;
    await writeFile('assets/presentation-covers/' + id + '.webp', canvas.toBuffer('image/webp', 84));
    item.files.push({ id, kind, path, pages: pdf.numPages });
    item.files.sort((a, b) => b.pages - a.pages);
  } finally {
    await task.destroy();
  }
}

const order = Object.values(labels).map(label => label.id);
const talks = [...entries.values()].sort((a, b) => b.year.localeCompare(a.year) ||
  order.indexOf(a.id) - order.indexOf(b.id));
await writeFile('data/presentation_index.json', JSON.stringify(talks, null, 2) + '\n');
console.log('Prepared ' + talks.length + ' presentations and ' + files.length + ' PDFs.');

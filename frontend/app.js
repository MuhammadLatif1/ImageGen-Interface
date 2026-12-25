'use strict';
/* ---------- UI strings (the only place with visible text) ---------- */
const T = {
  tabBoard: 'Ish maydoni', tabGallery: 'Galereya', tabModels: 'Modellar', allModels: 'Barcha modellar', prompt: 'Prompt', images: 'Kirish rasmlari', model: 'Model', result: 'Natija',
  promptHint: 'Nima qilish kerakligini inglizcha yozing', templates: 'Tayyor promptlar', history: 'Oldingi promptlar',
  add: "Rasm qo'shish: bosing, tashlang yoki Ctrl+V", imagesEmpty: "Rasm qo'shmasangiz, matndan rasm yaratiladi.",
  imagesFull: "10 ta rasm qo'shildi, bundan ko'pi mumkin emas.", image: 'Rasm', label: 'Izoh', remove: 'Rasmni olib tashlash',
  size: "O'lcham", sizeAuto: 'Avto (1-rasmdan)', steps: 'Qadamlar', seed: 'Seed', random: 'tasodifiy', variants: 'Variantlar',
  go: 'Yaratish', stop: 'Bekor qilish', stopping: 'Bekor qilinmoqda', queued: 'Navbatda', running: 'Yaratilmoqda',
  done: 'Tayyor.', cancelled: 'Bekor qilindi.', emptyResult: "Natija shu yerda ko'rinadi.", emptyGallery: "Hali rasm yo'q.",
  noModels: "Ishga tayyor model topilmadi. «Barcha modellar» oynasida nima yetishmayotgani yozilgan.",
  search: 'Model qidirish', kindAll: 'Barcha turlar', familyAll: 'Barcha oilalar', rescan: 'Qayta qidirish', scanStop: "Qidiruvni to'xtatish",
  scanning: (n, f) => `Qidirilmoqda, ${n} ta fayl topildi. ${f}`, scanDone: n => `${n} ta model fayli topildi.`,
  scanTruncated: "Disklar to'liq ko'rilmadi. ComfyUI topilmagan bo'lsa, papkasini pastda qo'shing.", scanEmpty: 'Mos model topilmadi.',
  scanMore: n => `Yana ${n} ta bor. Qidiruvdan foydalaning.`, folders: "Qo'shimcha papkalar",
  foldersHint: "Model yoki ComfyUI boshqa joyda bo'lsa, papkaning to'liq yo'lini yozing.", folderPath: "Papka yo'li, masalan D:\\AI\\ComfyUI",
  folderAdd: "Papka qo'shish", folderRemove: 'Olib tashlash', choose: 'Tanlash', chosen: 'Tanlangan', reveal: "Papkada ko'rsatish",
  nonCommercial: 'faqat notijorat', fixedSteps: n => `${n} qadam`,
  kinds: { checkpoint: 'Checkpoint', diffusion: 'Diffuzion model', diffusers: 'Diffusers', text_encoder: 'Matn kodlovchi', vae: 'VAE', lora: 'LoRA', controlnet: 'ControlNet', upscaler: 'Kattalashtiruvchi', vision: 'Vision', llm: 'Til modeli', unknown: "Noma'lum" },
  sources: { comfyui: 'ComfyUI', webui: 'A1111 / Forge', ollama: 'Ollama', lmstudio: 'LM Studio', huggingface: 'Hugging Face', folder: "Qo'shilgan papka" },
  reasons: {
    not_image_model: 'Bu til modeli, rasm yaratmaydi.', unknown_type: 'Model turi aniqlanmadi.', helper_file: 'Yordamchi fayl, boshqa modellar ishlatadi.',
    no_template: "Bu tur uchun tayyor sxema yo'q. ComfyUI workflowini workflows papkasiga qo'ying.", not_in_comfyui: "Ishlatish uchun faylni ComfyUI papkasiga ko'chiring.",
    wrong_folder: "Fayl noto'g'ri papkada. To'g'ri joyi:", missing_text_encoder: 'Matn kodlovchi yetishmaydi:', missing_vae: 'VAE fayli yetishmaydi:',
    mock_mode: 'Mock rejimda haqiqiy modellar ishlatilmaydi.',
  },
  save: 'Yuklab olish', use: 'Kirish rasmi qilish', reuse: 'Seedni olish', close: 'Yopish', fit: "Hammasini ko'rsatish",
  zoomIn: 'Kattalashtirish', zoomOut: 'Kichraytirish', ready: 'Tayyor', mock: 'Mock rejim: rasmlar soxta',
  demo: 'Demo rejim: server ulanmagan, rasmlar soxta', noServer: "Server bilan aloqa yo'q",
  range: (a, b) => b === 0 ? 'Faqat matndan rasm' : a === b ? `${a} ta rasm kerak` : `${a}-${b} ta rasm`,
  errors: {
    no_prompt: 'Avval prompt yozing.', no_model: 'Avval modelni tanlang.', bad_settings: "O'lcham, qadamlar yoki seed noto'g'ri.",
    bad_image: "Rasmni o'qib bo'lmadi. PNG, JPG yoki WebP fayl qo'shing.", image_too_big: 'Rasm fayli 50 MB dan katta.',
    too_many_images: "Bu model buncha rasmni qabul qilmaydi. Eng ko'pi:", too_few_images: "Bu modelga ko'proq rasm kerak. Kamida:",
    missing_node: "ComfyUI da kerakli blok yo'q. ComfyUI ni yangilang. GGUF modeli bo'lsa, ComfyUI-GGUF (leejet) ham kerak:",
    gguf_unsupported: "O'rnatilgan ComfyUI-GGUF bu modelni o'qiy olmadi. leejet/ComfyUI-GGUF ni o'rnating yoki safetensors fayl ishlating:",
    bad_folder: "Bunday papka topilmadi. To'liq yo'lini yozing:",
    unknown_model: 'Bunday model topilmadi:', unknown_job: "Vazifa topilmadi. Server qayta ishga tushgan bo'lishi mumkin.",
    workflow_ui_format: 'Workflow API formatda emas. ComfyUI da "Export (API)" orqali saqlang.', workflow_invalid: "Workflow fayli noto'g'ri.",
    workflow_no_prompt: 'Workflowda prompt bloki topilmadi. Matn blokini PROMPT deb nomlang.', workflow_no_output: "Workflowda SaveImage bloki yo'q.",
    comfy_offline: "ComfyUI ishlamayapti. Uni ishga tushirib, qayta urinib ko'ring.", comfy_rejected: 'ComfyUI workflowni qabul qilmadi:',
    comfy_error: 'ComfyUI xatosi:', comfy_interrupted: "Yaratish ComfyUI ichida to'xtatildi.", comfy_lost: "ComfyUI vazifani yo'qotdi. Qayta urinib ko'ring.",
    comfy_no_image: 'ComfyUI rasm qaytarmadi.', out_of_memory: "Videoxotira yetmadi. O'lchamni yoki rasmlar sonini kamaytiring.",
    no_server: "Server bilan aloqa yo'q. Dastur ishlayotganini tekshiring.", internal: 'Kutilmagan xato:',
  },
};
/* Prompts go to the model, so they stay in English. */
const TEMPLATES = {
  'Fonni almashtirish': 'Replace the background of image 1 with a quiet beach at sunset. Keep the subject unchanged.',
  'Rasmlarni birlashtirish': 'Place the object from image 1 into the scene from image 2 with matching light and shadows.',
  "Uslubni o'zgartirish": 'Redraw image 1 as a soft watercolor painting.',
  "Obyekt qo'shish": 'Add a red umbrella to image 1, matching its light and perspective.',
  'Obyektni olib tashlash': 'Remove the object in the center of image 1 and fill the area naturally.',
  'Fonni olib tashlash': 'Remove the background, and output a PNG image',
  'Shaffof fonli rasm': 'This is an RGBA image with transparency. A cute cartoon dragon sticker. The image has alpha channel and the background is transparent.',
  'Matndan rasm': 'A small mountain village at dawn, mist in the valley, soft light.',
};
const MAX_IMAGES = 10;
const DEMO = window.DEMO_MODE ?? (location.protocol === 'file:' || new URLSearchParams(location.search).has('demo'));

const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
const recall = (key, fallback) => { try { return JSON.parse(localStorage.getItem('imagegen.' + key)) ?? fallback; } catch { return fallback; } };
const remember = (key, value) => { try { localStorage.setItem('imagegen.' + key, JSON.stringify(value)); } catch { /* private mode */ } };
const errorText = e => { const t = T.errors[e.code] || T.errors.internal; return e.detail ? `${t} ${e.detail}` : t; };

/* ---------- server API, and a stand-in for DEMO mode ---------- */
class ApiError extends Error { constructor(code, detail = '') { super(code); this.code = code; this.detail = detail; } }
async function call(url, options) {
  let res;
  try { res = await fetch(url, options); } catch { throw new ApiError('no_server'); }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(body.error?.code || (res.status === 422 ? 'bad_settings' : 'internal'), body.error?.detail || '');
  return body;
}
const server = {
  status: () => call('/api/status'),
  generate(p) {
    const form = new FormData();
    for (const [k, v] of Object.entries(p)) if (k !== 'images') form.append(k, v);
    p.images.forEach(f => form.append('images', f, f.name || 'image.png'));
    return call('/api/generate', { method: 'POST', body: form });
  },
  active: () => call('/api/jobs'),
  job: id => call('/api/jobs/' + id),
  cancel: id => call(`/api/jobs/${id}/cancel`, { method: 'POST' }),
  gallery: () => call('/api/gallery'),
  post: (path, body) => call('/api/models/' + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) }),
  library: () => call('/api/models'),
  scanStatus: () => call('/api/models/scan/status'),
};
const demo = {
  items: [], current: null, active: '', folders: [],
  async status() {
    const m = (id, name, max_images, extra) => ({ id, name, min_images: 0, max_images, error: null, ...extra });
    return { ready: true, engine: 'demo', steps: 40, active: this.active, scan: { finished: 1 }, models: [
      m('qwen', 'Qwen-Image-2.1 (demo)', 10, { steps: 40, non_commercial: true }), m('turbo', 'Qwen-Image-2.1-Turbo (demo)', 10, { fixed_steps: 8, non_commercial: true }),
      m('sdxl', 'SDXL (demo)', 0, { steps: 30 })] };
  },
  async generate(p) {
    const seed = p.seed === '' ? Math.floor(Math.random() * 1e6) : +p.seed;
    return this.current = { ...p, id: 'demo', seed, status: 'running', progress: 0, error: null, results: [], start: Date.now() };
  },
  async active() { return []; },
  async job() {
    const j = this.current;
    if (j.status !== 'running') return j;
    j.progress = Math.min(1, (Date.now() - j.start) / (1500 * j.variants));
    while (j.results.length < Math.floor(j.progress * j.variants + 1e-9)) {
      const seed = j.seed + j.results.length;
      const r = { url: this.draw(seed, j.width || 768, j.height || (j.images.length ? 768 : 1024)), file: `demo-${seed}.png`, seed, model: j.model, prompt: j.prompt };
      j.results.push(r); this.items.unshift(r);
    }
    if (j.progress === 1) j.status = 'done';
    return j;
  },
  async cancel() { this.current.status = 'cancelled'; },
  async gallery() { return this.items; },
  async post(path, body) {
    if (path === 'select') this.active = body.model;
    if (path === 'folders') this.folders = body.remove ? this.folders.filter(f => f !== body.path) : [...this.folders, body.path];
    return {};
  },
  async scanStatus() { return { running: false, total: 5 }; },
  async library() {
    const i = (id, name, kind, family, gb, source, model, reason = null) => ({ id, name, kind, family, format: name.split('.').pop(), quant: '', size_bytes: gb * 1e9, path: `ComfyUI/models/${name}`, source, model, runnable: !!model, reason });
    return { folders: this.folders, scan: await this.scanStatus(), items: [
      i('1', 'qwen_image_2.1_int8.safetensors', 'diffusion', 'qwen-image-2.1', 6.8, 'comfyui', 'qwen'), i('2', 'qwen_image_2.1_turbo.safetensors', 'diffusion', 'qwen-image-2.1-turbo', 6.8, 'comfyui', 'turbo'),
      i('3', 'sd_xl_base_1.0.safetensors', 'checkpoint', 'sdxl', 6.9, 'comfyui', 'sdxl'), i('4', 'qwen3vl_8b_int8.safetensors', 'text_encoder', 'qwen3-vl-8b', 8.7, 'comfyui', '', { code: 'helper_file', detail: '' }),
      i('5', 'gemma3:4b', 'llm', 'gemma3', 3.3, 'ollama', '', { code: 'not_image_model', detail: '' })] };
  },
  draw(seed, w, h) {
    const c = el('canvas', { width: w, height: h }), g = c.getContext('2d'), hue = seed * 47 % 360;
    const sky = g.createLinearGradient(0, 0, 0, h);
    sky.addColorStop(0, `hsl(${hue} 40% 35%)`); sky.addColorStop(1, `hsl(${hue + 40} 60% 75%)`);
    g.fillStyle = sky; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 4; i++) {
      g.fillStyle = `hsl(${hue + 15} 30% ${46 - i * 11}%)`; g.beginPath(); g.moveTo(0, h);
      for (let x = 0; x <= w; x += 6) g.lineTo(x, h * (.5 + i * .12) + Math.sin(x / w * (4 + i) + seed + i) * h * .05);
      g.lineTo(w, h); g.fill();
    }
    g.fillStyle = '#fff'; g.font = '22px sans-serif'; g.fillText(`DEMO  seed ${seed}`, 18, h - 20);
    return c.toDataURL();
  },
};
const api = DEMO ? demo : server;

/* ---------- state ---------- */
let images = [];            // {file, url, label}
let models = [];
let model = '';
let defaultSteps = 40, canReveal = false, stepsFor = null;
let variants = 1;
let busy = false, jobId = null, stopping = false;

/* ---------- input images ---------- */
function addFiles(files) {
  for (const file of files) {
    if (!file.type.startsWith('image/')) continue;
    if (images.length >= MAX_IMAGES) { say(T.imagesFull, true); break; }
    images.push({ file, url: URL.createObjectURL(file), label: '' });
  }
  renderImages();
}
function renderImages() {
  $('images').replaceChildren(...images.map((im, i) => {
    const label = el('input', { value: im.label, placeholder: T.label, oninput: e => { im.label = e.target.value; } });
    label.setAttribute('aria-label', `${T.label}: ${T.image} ${i + 1}`);
    const remove = el('button', { textContent: '×', title: T.remove, onclick: () => { URL.revokeObjectURL(im.url); images.splice(i, 1); renderImages(); } });
    remove.setAttribute('aria-label', `${T.remove} ${i + 1}`);
    return el('div', { className: 'img' }, el('img', { src: im.url, alt: `${T.image} ${i + 1}` }), el('b', { textContent: i + 1 }), remove, label);
  }));
  $('images').hidden = $('chips').hidden = !images.length;
  $('chips').replaceChildren(...images.map((_, i) => el('button', { textContent: `image ${i + 1}`, onclick: () => {
    const p = $('prompt'); p.setRangeText(`image ${i + 1}`, p.selectionStart, p.selectionEnd, 'end'); p.focus();
  } })));
  $('add').disabled = images.length >= MAX_IMAGES;
  $('imagesNote').textContent = images.length >= MAX_IMAGES ? T.imagesFull : images.length ? '' : T.imagesEmpty;
  $('imagesNote').hidden = !$('imagesNote').textContent;
  drawWires();
}

/* ---------- models: one is chosen from the installed ones ---------- */
function renderModels() {
  if (!models.some(m => m.id === model && !m.error)) model = models.find(m => !m.error)?.id || '';
  $('models').replaceChildren(...models.map(m => {
    const radio = el('input', { type: 'radio', name: 'model', checked: m.id === model, disabled: !!m.error, onchange: () => selectModel(m.id) });
    return el('label', { className: 'model' + (m.error ? ' off' : '') }, radio, el('span', { textContent: m.name }),
      el('small', { textContent: m.error ? errorText(m.error) : [T.range(m.min_images, m.max_images), m.fixed_steps && T.fixedSteps(m.fixed_steps), m.non_commercial && T.nonCommercial].filter(Boolean).join(', ') }));
  }));
  if (!models.length) $('models').append(el('p', { className: 'note', textContent: T.noModels }));
  applySteps();
}
/* Each model has its own recommended step count; Turbo runs a fixed schedule. */
function applySteps() {
  if (stepsFor === model) return;
  stepsFor = model;
  const m = models.find(x => x.id === model);
  $('steps').value = m?.fixed_steps || m?.steps || defaultSteps;
  $('steps').disabled = !!m?.fixed_steps;
}
async function selectModel(id) {
  model = id; renderModels();
  try { await api.post('select', { model: id }); } catch (e) { say(errorText(e), true); }
}
async function refreshStatus() {
  let text, ok = false;
  try {
    const s = await api.status();
    ok = s.ready;
    text = DEMO ? T.demo : s.engine === 'mock' ? T.mock : ok ? T.ready : errorText({ code: s.error.code });
    defaultSteps = s.steps; canReveal = !!s.can_reveal;
    if (!model) model = s.active;
    if (JSON.stringify(s.models) !== JSON.stringify(models) || !$('models').children.length) { models = s.models; renderModels(); }
  } catch { text = T.noServer; }
  $('status').classList.toggle('on', ok);
  $('status').lastElementChild.textContent = text;
}

/* ---------- generation ---------- */
const say = (text, bad = false) => { $('message').textContent = text; $('message').classList.toggle('err', bad); };
function setBusy(on) {
  busy = on; stopping = false;
  $('go').textContent = on ? T.stop : T.go; $('go').classList.toggle('stop', on); $('go').disabled = false;
  $('bar').hidden = !on; $('bar').value = 0; $('wires').classList.toggle('busy', on);
}
async function start() {
  const prompt = $('prompt').value.trim();
  if (!prompt) { say(T.errors.no_prompt, true); $('prompt').focus(); return; }
  if (!model) { say(T.errors.no_model, true); return; }
  if (!$('steps').checkValidity() || !$('seed').checkValidity()) { say(T.errors.bad_settings, true); return; }
  const [width, height] = $('size').value.split('x').map(Number);
  setBusy(true); say(T.queued);
  try {
    const job = await api.generate({ prompt, model, width, height, steps: $('steps').value || 0, seed: $('seed').value, variants, images: images.map(i => i.file) });
    remember('history', [prompt, ...recall('history', []).filter(p => p !== prompt)].slice(0, 30));
    renderHistory(); renderResults([]);
    await follow(job.id);
  } catch (e) { say(errorText(e), true); setBusy(false); }
}
async function follow(id) {
  jobId = id; setBusy(true);
  let shown = 0;
  try {
    for (;;) {
      let job;
      try { job = await api.job(id); } catch (e) {
        if (e.code !== 'no_server') throw e;
        say(T.noServer, true); await sleep(2000); continue;
      }
      if (job.results.length !== shown) { shown = job.results.length; renderResults(job.results); }
      $('bar').value = job.progress;
      if (job.status === 'done') { say(T.done); break; }
      if (job.status === 'cancelled') { say(T.cancelled); break; }
      if (job.status === 'error') { say(errorText(job.error), true); break; }
      say(stopping ? T.stopping : job.status === 'queued' ? T.queued : `${T.running}: ${Math.round(job.progress * 100)}%`);
      await sleep(400);
    }
  } catch (e) { say(errorText(e), true); }
  jobId = null; setBusy(false);
}
async function stop() {
  if (!jobId) return;
  stopping = true; $('go').disabled = true; say(T.stopping);
  try { await api.cancel(jobId); } catch (e) { stopping = false; $('go').disabled = false; say(errorText(e), true); }
}

/* ---------- results and gallery ---------- */
function card(r) {
  const img = el('img', { src: r.url, alt: r.prompt, onload: drawWires, onclick: () => { $('viewer').firstElementChild.src = r.url; $('viewer').showModal(); } });
  const save = () => el('a', { href: r.url, download: r.file }).click();
  const use = async () => {
    const blob = await (await fetch(r.url)).blob();
    showTab('board'); addFiles([new File([blob], r.file, { type: 'image/png' })]);
  };
  const reuse = () => { $('seed').value = r.seed; showTab('board'); };
  return el('div', { className: 'card' }, img, el('p', { textContent: `${models.find(m => m.id === r.model)?.name || r.model}, seed ${r.seed}`, title: r.prompt }),
    el('div', { className: 'acts' }, el('button', { textContent: T.save, onclick: save }), el('button', { textContent: T.use, onclick: use }), el('button', { textContent: T.reuse, onclick: reuse })));
}
const cards = (list, empty) => list.length ? el('div', { className: 'cards' + (list.length > 1 ? ' many' : '') }, ...list.map(card)) : el('p', { className: 'note empty', textContent: empty });
function renderResults(list) { $('results').replaceChildren(cards(list, T.emptyResult)); drawWires(); }
async function showTab(name) {
  for (const id of ['board', 'library', 'gallery']) $(id).hidden = id !== name;
  document.querySelectorAll('nav button').forEach(b => b.setAttribute('aria-current', b.dataset.tab === name));
  if (name === 'board') return drawWires();
  if (name === 'library') return watchLibrary();
  try { $('galleryItems').replaceChildren(cards(await api.gallery(), T.emptyGallery)); }
  catch (e) { $('galleryItems').replaceChildren(el('p', { className: 'note err', textContent: errorText(e) })); }
}

/* ---------- models found on this PC ---------- */
const MAX_ROWS = 300;
let library = { items: [], folders: [] };
let watching = false;
const size = b => b >= 1e9 ? (b / 1e9).toFixed(1).replace('.', ',') + ' GB' : Math.max(1, Math.round(b / 1e6)) + ' MB';
const reasonText = r => `${T.reasons[r.code] || r.code} ${r.detail}`.trim();
function fillFilter(select, first, values) {
  const old = select.value;
  select.replaceChildren(new Option(first, ''), ...values.map(([v, t]) => new Option(t, v)));
  select.value = values.some(([v]) => v === old) ? old : '';
}
function renderLibrary() {
  const all = library.items;
  fillFilter($('kind'), T.kindAll, Object.entries(T.kinds).filter(([k]) => all.some(i => i.kind === k)));
  fillFilter($('family'), T.familyAll, [...new Set(all.map(i => i.family))].filter(f => f !== 'unknown').sort().map(f => [f, f]));
  const q = $('search').value.trim().toLowerCase();
  const list = all.filter(i => (!$('kind').value || i.kind === $('kind').value) && (!$('family').value || i.family === $('family').value)
    && (!q || `${i.name} ${i.path}`.toLowerCase().includes(q))).sort((a, b) => b.runnable - a.runnable);
  $('found').replaceChildren(...list.slice(0, MAX_ROWS).map(i => {
    const meta = [T.kinds[i.kind], i.family !== 'unknown' && i.family, i.quant, size(i.size_bytes), T.sources[i.source]].filter(Boolean).join(', ');
    const acts = el('div', { className: 'acts' });
    if (canReveal && i.path) acts.append(el('button', { textContent: T.reveal, onclick: () => api.post('reveal', { id: i.id }).catch(e => { $('scanNote').textContent = errorText(e); }) }));
    if (i.runnable) acts.append(el('button', { textContent: i.model === model ? T.chosen : T.choose, disabled: i.model === model, onclick: async () => {
      await refreshStatus(); await selectModel(i.model); showTab('board');
    } }));
    return el('div', { className: 'item' + (i.runnable ? '' : ' off') },
      el('div', {}, el('b', { textContent: i.name }), el('p', { className: 'note', textContent: meta }), el('p', { className: 'note', textContent: i.path }),
        i.reason ? el('p', { className: 'note' + (i.reason.code.startsWith('missing') || i.reason.code === 'wrong_folder' ? ' why' : ''), textContent: reasonText(i.reason) }) : ''), acts);
  }));
  if (!list.length && !library.scan?.running) $('found').append(el('p', { className: 'note', textContent: T.scanEmpty }));
  if (list.length > MAX_ROWS) $('found').append(el('p', { className: 'note', textContent: T.scanMore(list.length - MAX_ROWS) }));
  $('folders').replaceChildren(...library.folders.map(f => el('div', { className: 'item' }, el('div', { textContent: f }),
    el('button', { textContent: T.folderRemove, onclick: () => changeFolder(f, true) }))));
}
function renderScan(s) {
  $('rescan').textContent = s.running ? T.scanStop : T.rescan; $('rescan').dataset.running = s.running ? '1' : '';
  $('scanNote').textContent = s.running ? T.scanning(s.found, s.folder) : s.error ? `${T.errors.internal} ${s.error}` : T.scanDone(s.total) + (s.truncated ? ' ' + T.scanTruncated : '');
}
async function watchLibrary() {
  if (watching) return;
  watching = true;
  try {
    let s = await api.scanStatus();
    library = await api.library(); renderScan(s); renderLibrary();
    while (s.running && !$('library').hidden) { await sleep(400); s = await api.scanStatus(); renderScan(s); }
    if (!s.running) { library = await api.library(); renderScan(s); renderLibrary(); refreshStatus(); }
  } catch (e) { $('scanNote').textContent = errorText(e); }
  watching = false;
}
async function changeFolder(path, remove) {
  $('folderError').textContent = '';
  try { await api.post('folders', { path, remove }); if (!remove) $('folder').value = ''; await watchLibrary(); }
  catch (e) { $('folderError').textContent = errorText(e); }
}

/* ---------- canvas: pan, zoom, movable blocks, wires ---------- */
const HOME = { bPrompt: [0, 0], bImages: [0, 330], bModel: [450, 60], bResult: [860, 0] };
const pos = { ...structuredClone(HOME), ...recall('layout', {}) };
const view = { x: 0, y: 0, k: 1 };
const stacked = matchMedia('(max-width: 800px)');
function place() {
  for (const [id, [x, y]] of Object.entries(pos)) Object.assign($(id).style, { left: x + 'px', top: y + 'px' });
  $('world').style.transform = `translate(${view.x}px,${view.y}px) scale(${view.k})`;
  $('board').style.backgroundPosition = `${view.x}px ${view.y}px`;
}
function fitView() {
  const boxes = Object.keys(pos).map($), pad = 24;
  const x0 = Math.min(...boxes.map(b => b.offsetLeft)), y0 = Math.min(...boxes.map(b => b.offsetTop));
  const w = Math.max(...boxes.map(b => b.offsetLeft + b.offsetWidth)) - x0, h = Math.max(...boxes.map(b => b.offsetTop + b.offsetHeight)) - y0;
  const W = $('board').clientWidth, H = $('board').clientHeight;
  view.k = Math.max(.35, Math.min(1.15, (W - 2 * pad) / w, (H - 2 * pad) / h));
  view.x = Math.max(pad, (W - w * view.k) / 2) - x0 * view.k; view.y = pad - y0 * view.k;
  place();
}
function zoomAt(factor, cx = $('board').clientWidth / 2, cy = $('board').clientHeight / 2) {
  const k = Math.max(.35, Math.min(2.5, view.k * factor)), f = k / view.k;
  view.x = cx - (cx - view.x) * f; view.y = cy - (cy - view.y) * f; view.k = k; place();
}
function drawWires() {
  if ($('board').hidden || stacked.matches) return;
  const o = $('world').getBoundingClientRect();
  const box = e => { const r = e.getBoundingClientRect(); return { l: (r.left - o.left) / view.k, r: (r.right - o.left) / view.k, y: (r.top + r.height / 2 - o.top) / view.k }; };
  const panel = id => box($(id).querySelector('.panel'));
  const m = panel('bModel'), out = panel('bResult'), imgs = [...document.querySelectorAll('.img')].map(box);
  let svg = '';
  const wire = (a, b, y2) => {
    const d = Math.max(45, Math.abs(b.l - a.r) / 2);
    svg += `<path d="M${a.r} ${a.y}C${a.r + d} ${a.y} ${b.l - d} ${y2} ${b.l} ${y2}"/><circle cx="${a.r}" cy="${a.y}" r="4"/><circle cx="${b.l}" cy="${y2}" r="4"/>`;
  };
  wire(panel('bPrompt'), m, m.y - 14);
  (imgs.length ? imgs : [panel('bImages')]).forEach(i => wire(i, m, m.y + 14));
  wire(m, out, Math.min(out.y, m.y));
  $('wires').innerHTML = svg;   // numbers only
}
function drag(e, move, end) {
  const target = e.currentTarget, id = e.pointerId;
  let x = e.clientX, y = e.clientY;
  target.setPointerCapture(id);
  const onMove = ev => { if (ev.pointerId === id) { move(ev.clientX - x, ev.clientY - y); x = ev.clientX; y = ev.clientY; } };
  const onEnd = ev => {
    if (ev.pointerId !== id) return;
    target.removeEventListener('pointermove', onMove); target.removeEventListener('pointerup', onEnd); target.removeEventListener('pointercancel', onEnd); end?.();
  };
  target.addEventListener('pointermove', onMove); target.addEventListener('pointerup', onEnd); target.addEventListener('pointercancel', onEnd);
}
$('board').addEventListener('pointerdown', e => {
  if (stacked.matches || e.button > 1 || e.target.closest('.block,#zoomer')) return;
  $('board').classList.add('pan');
  drag(e, (dx, dy) => { view.x += dx; view.y += dy; place(); }, () => $('board').classList.remove('pan'));
});
document.querySelectorAll('.block>h2').forEach(h => h.addEventListener('pointerdown', e => {
  if (stacked.matches || e.button) return;
  const p = pos[h.parentElement.id];
  drag(e, (dx, dy) => { p[0] += dx / view.k; p[1] += dy / view.k; place(); drawWires(); }, () => remember('layout', pos));
}));
$('board').addEventListener('wheel', e => {
  if (stacked.matches) return;
  if (!e.ctrlKey && e.target.closest('textarea,#models')) return;   // let these scroll
  e.preventDefault();
  const r = $('board').getBoundingClientRect();
  zoomAt(Math.exp(-Math.max(-100, Math.min(100, e.deltaY)) * .0015), e.clientX - r.left, e.clientY - r.top);
}, { passive: false });
$('zoomIn').onclick = () => zoomAt(1.2);
$('zoomOut').onclick = () => zoomAt(1 / 1.2);
$('fit').onclick = () => { Object.assign(pos, structuredClone(HOME)); remember('layout', pos); place(); fitView(); drawWires(); };

/* ---------- wiring up ---------- */
function renderHistory() {
  const short = p => p.length > 60 ? p.slice(0, 60) + '…' : p;
  $('history').replaceChildren(new Option(T.history, ''), ...recall('history', []).map(p => new Option(short(p), p)));
}
function init() {
  document.querySelectorAll('[data-t]').forEach(e => { e.textContent = T[e.dataset.t]; });
  document.querySelectorAll('[data-p]').forEach(e => { e.placeholder = T[e.dataset.p]; });
  document.querySelectorAll('[data-l]').forEach(e => { e.setAttribute('aria-label', T[e.dataset.l]); });
  document.querySelectorAll('nav button').forEach(b => { b.onclick = () => showTab(b.dataset.tab); });
  $('add').textContent = T.add;
  $('size').append(new Option(T.sizeAuto, '0x0'), ...['1024x1024', '768x1024', '1024x768', '768x1344', '1344x768', '640x896', '512x512', '1536x1536', '2048x2048'].map(s => new Option(s.replace('x', ' × '), s)));
  $('templates').append(new Option(T.templates, ''), ...Object.entries(TEMPLATES).map(([k, v]) => new Option(k, v)));
  $('templates').onchange = $('history').onchange = e => { if (e.target.value) $('prompt').value = e.target.value; e.target.value = ''; };
  $('variants').append(...[1, 2, 4].map(n => {
    const b = el('button', { textContent: n, onclick: () => { variants = n; [...$('variants').children].forEach(c => c.setAttribute('aria-pressed', c === b)); } });
    b.setAttribute('aria-pressed', n === variants);
    return b;
  }));
  $('openLibrary').onclick = () => showTab('library');
  $('search').oninput = $('kind').onchange = $('family').onchange = renderLibrary;
  $('rescan').onclick = async () => { await api.post($('rescan').dataset.running ? 'scan/cancel' : 'scan').catch(() => {}); watchLibrary(); };
  $('folderForm').onsubmit = e => { e.preventDefault(); changeFolder($('folder').value, false); };
  $('go').onclick = () => busy ? stop() : start();
  $('add').onclick = () => $('file').click();
  $('file').onchange = e => { addFiles(e.target.files); e.target.value = ''; };
  addEventListener('dragover', e => { e.preventDefault(); $('board').classList.add('over'); });
  addEventListener('dragleave', e => { if (!e.relatedTarget) $('board').classList.remove('over'); });
  addEventListener('drop', e => { e.preventDefault(); $('board').classList.remove('over'); addFiles(e.dataTransfer.files); });
  addEventListener('paste', e => { if (e.clipboardData.files.length) { e.preventDefault(); addFiles(e.clipboardData.files); } });
  $('viewer').lastElementChild.onclick = () => $('viewer').close();
  $('viewer').firstElementChild.onclick = () => $('viewer').close();
  renderHistory(); renderImages(); renderResults([]); setBusy(false); showTab('board');
}
async function boot() {
  init();
  await refreshStatus();
  place(); fitView(); drawWires();
  const ro = new ResizeObserver(drawWires);
  document.querySelectorAll('.block').forEach(b => ro.observe(b));
  addEventListener('resize', () => { fitView(); drawWires(); });
  setInterval(refreshStatus, 5000);
  try { const [job] = await api.active(); if (job) follow(job.id); } catch { /* shown in the status line */ }
}
boot();

// On Vercel the page is served separately from the video server.
const API = location.hostname.endsWith('.vercel.app') ? 'https://text2reels.onrender.com' : '';
const STORE = 'text2reel';
const MAX_BATCH = 5;
const PRESETS = [
  ['Sunset', '#ff5e62', '#7b4397', '#ffffff'],
  ['Violet', '#8569e4', '#8569e4', '#ffffff'],
  ['Midnight', '#0d1128', '#301952', '#f0f0ff'],
  ['Ocean', '#005c97', '#041e42', '#ebfaff'],
  ['Dark', '#1e1e1e', '#1e1e1e', '#ffffff'],
  ['Paper', '#faf6ee', '#eee4d2', '#28221c'],
  ['Forest', '#134e4a', '#052e16', '#ecfdf5'],
  ['Rose', '#fbcfe8', '#fda4af', '#4a0d25'],
  ['Gold', '#111111', '#3a2a05', '#ffd166'],
];
const FIELDS = ['text', 'subtext', 'capitalize', 'batch', 'background', 'background2', 'color', 'font', 'duration', 'watermark', 'autoDownload'];
const GROUPS = ['direction', 'align', 'size'];

const el = id => document.getElementById(id);
const form = el('form');
const isCheck = id => el(id).type === 'checkbox';
let previewTimer;
let previewRequest;
let busy = false;
let madeUrls = [];

// ---------- settings remembered between visits ----------
function snapshot() {
  const state = {};
  for (const id of FIELDS) state[id] = isCheck(id) ? el(id).checked : el(id).value;
  for (const name of GROUPS) state[name] = form.elements[name].value;
  return state;
}

function apply(state) {
  for (const id of FIELDS) {
    if (!(id in state)) continue;
    if (isCheck(id)) el(id).checked = state[id] === true;
    else el(id).value = state[id];
  }
  for (const name of GROUPS) if (state[name]) form.elements[name].value = state[name];
}

const DEFAULTS = snapshot();

function save() {
  try { localStorage.setItem(STORE, JSON.stringify(snapshot())); } catch (error) { /* private mode */ }
}

function restore() {
  try {
    const state = JSON.parse(localStorage.getItem(STORE));
    if (state) apply(state);
    else el('watermark').value = localStorage.getItem('watermark') || '';
  } catch (error) { /* ignore damaged storage */ }
}

// ---------- colours ----------
function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map(i => {
    const v = parseInt(hex.slice(i, i + 2), 16) / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a, b) {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high + 0.05) / (low + 0.05);
}

function hsl(h, s, l) {
  const a = s * Math.min(l, 1 - l);
  const channel = n => {
    const k = (n + h / 30) % 12;
    return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, '0');
  };
  return `#${channel(0)}${channel(8)}${channel(4)}`;
}

function setColours(background, background2, color) {
  el('background').value = background;
  el('background2').value = background2;
  el('color').value = color;
  changed();
}

for (const [name, top, bottom, text] of PRESETS) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'preset';
  button.title = name;
  button.dataset.colours = [top, bottom, text].join();
  button.style.background = `linear-gradient(${top}, ${bottom})`;
  button.style.color = text;
  button.textContent = 'Aa';
  button.setAttribute('aria-label', `${name} colours`);
  button.addEventListener('click', () => setColours(top, bottom, text));
  el('presets').append(button);
}

el('surprise').addEventListener('click', () => {
  const hue = Math.random() * 360;
  if (Math.random() < 0.7) setColours(hsl(hue, 0.7, 0.34), hsl((hue + 50) % 360, 0.65, 0.16), '#ffffff');
  else setColours(hsl(hue, 0.8, 0.93), hsl((hue + 40) % 360, 0.8, 0.84), hsl(hue, 0.6, 0.15));
});

// ---------- requests ----------
function reels() {
  const text = el('text').value;
  const subtext = el('subtext').value;
  if (!el('batch').checked) return [{ text, subtext }];
  return text.split(/^\s*---\s*$/m).map(block => {
    const lines = block.split('\n');
    const own = lines.filter(line => /^\s*sub:/i.test(line)).map(line => line.replace(/^\s*sub:/i, '').trim());
    return {
      text: lines.filter(line => !/^\s*sub:/i.test(line)).join('\n').trim(),
      subtext: own.join('\n') || subtext,
    };
  }).filter(reel => reel.text);
}

function body(reel) {
  const state = snapshot();
  return {
    ...reel,
    background: state.background,
    background2: state.background2,
    color: state.color,
    direction: state.direction,
    font: state.font,
    align: state.align,
    size: state.size,
    capitalize: state.capitalize,
    watermark: state.watermark,
    duration: Number(state.duration),
  };
}

function post(url, data, signal) {
  return fetch(API + url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
    signal,
  });
}

function say(message, kind = '') {
  el('status').textContent = message;
  el('status').className = kind;
}

async function updatePreview() {
  if (previewRequest) previewRequest.abort();
  previewRequest = new AbortController();
  const reel = reels()[0] || { text: '', subtext: el('subtext').value };
  if (!reel.text.trim()) reel.text = 'Your text appears here';
  try {
    const response = await post('/preview', body(reel), previewRequest.signal);
    if (!response.ok) {
      el('previewNote').textContent = (await response.json()).error;
      el('previewNote').hidden = false;
      return;
    }
    el('previewNote').hidden = true;
    const url = URL.createObjectURL(await response.blob());
    const old = el('preview').src;
    el('preview').src = url;
    if (old) URL.revokeObjectURL(old);
  } catch (error) {
    // A newer keystroke replaced this request, or the server is offline.
  }
}

function refresh() {
  const batch = el('batch').checked;
  el('text').maxLength = batch ? 1000 * MAX_BATCH : 1000;
  el('batchHelp').hidden = !batch;
  const count = reels().length;
  el('count').textContent = batch ? `${count} reel${count === 1 ? '' : 's'}` : `${el('text').value.length} / 1000`;
  el('seconds').textContent = `${el('duration').value} seconds`;
  el('go').textContent = busy ? 'Creating...' : batch && count > 1 ? `Create ${Math.min(count, MAX_BATCH)} videos` : 'Create video';

  const colours = ['background', 'background2', 'color'].map(id => el(id).value);
  el('contrast').hidden = Math.min(contrast(colours[2], colours[0]), contrast(colours[2], colours[1])) >= 2.5;
  for (const button of el('presets').children) {
    button.setAttribute('aria-pressed', button.dataset.colours === colours.join());
  }
}

function changed() {
  refresh();
  save();
  clearTimeout(previewTimer);
  previewTimer = setTimeout(updatePreview, 350);
}

// ---------- results ----------
function fileName(text, extension) {
  const slug = text.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, '-').replace(/^-+|-+$/g, '').slice(0, 40);
  return `${slug || 'text2reel'}.${extension}`;
}

function download(url, name) {
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
}

function addButton(parent, label, action) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'ghost';
  button.textContent = label;
  button.addEventListener('click', action);
  parent.append(button);
}

async function showResult(videoUrl, reel) {
  const card = document.createElement('article');
  card.className = 'result card';
  const video = document.createElement('video');
  video.controls = true;
  video.playsInline = true;
  video.src = API + videoUrl + '?play=1';
  const actions = document.createElement('div');
  actions.className = 'resultActions';
  card.append(video, actions);
  el('results').append(card);

  const response = await fetch(API + videoUrl);
  if (!response.ok) throw new Error('The video could not be downloaded.');
  const name = fileName(reel.text, 'mp4');
  const file = new File([await response.blob()], name, { type: 'video/mp4' });
  const url = URL.createObjectURL(file);
  madeUrls.push(url);
  addButton(actions, '⬇ Download', () => download(url, name));
  // Phones can hand the file straight to Instagram, TikTok, WhatsApp and so on.
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    addButton(actions, '📤 Share', () => navigator.share({ files: [file] }).catch(() => {}));
  }
  if (el('autoDownload').checked) download(url, name);
}

const wait = seconds => new Promise(resolve => setTimeout(resolve, seconds * 1000));

async function makeVideo(data, label) {
  for (let attempt = 1; ; attempt++) {
    const response = await post('/generate-video', data);
    const result = await response.json();
    if (response.ok) return result.videoUrl;
    const retry = Number(response.headers.get('Retry-After')) || 5;
    if (response.status !== 429 || attempt >= 4 || retry > 90) throw new Error(result.error);
    say(`${label}: waiting ${retry} seconds for the server...`);
    await wait(retry);
  }
}

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (busy) return;
  const list = reels();
  if (!list.length || !list[0].text.trim()) return say('Please enter some text.', 'bad');
  if (list.length > MAX_BATCH) return say(`Up to ${MAX_BATCH} reels at once.`, 'bad');

  busy = true;
  el('go').disabled = true;
  el('progress').hidden = false;
  el('results').replaceChildren();
  madeUrls.forEach(url => URL.revokeObjectURL(url));
  madeUrls = [];
  refresh();

  const bodies = list.map(body);
  let done = 0;
  try {
    for (const data of bodies) {
      const label = list.length > 1 ? `Video ${done + 1} of ${list.length}` : 'Your video';
      say(`Creating ${label.toLowerCase()}...`);
      await showResult(await makeVideo(data, label), list[done]);
      done++;
    }
    say(`${done > 1 ? `${done} videos are` : 'Your video is'} ready.`, 'good');
    el('results').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  } catch (error) {
    say(`${done ? `${done} made. ` : ''}${error.message || 'Something went wrong.'}`, 'bad');
  } finally {
    busy = false;
    el('go').disabled = false;
    el('progress').hidden = true;
    refresh();
  }
});

el('saveImage').addEventListener('click', async () => {
  const reel = reels()[0];
  if (!reel || !reel.text.trim()) return say('Please enter some text.', 'bad');
  try {
    const response = await post('/preview', { ...body(reel), full: true });
    if (!response.ok) throw new Error((await response.json()).error);
    const url = URL.createObjectURL(await response.blob());
    download(url, fileName(reel.text, 'png'));
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  } catch (error) {
    say(error.message || 'Could not save the image.', 'bad');
  }
});

el('reset').addEventListener('click', () => {
  if (!confirm('Clear your text and settings in this browser?')) return;
  apply(DEFAULTS);
  try { localStorage.removeItem('watermark'); } catch (error) { /* private mode */ }
  changed();
});

form.addEventListener('input', changed);
form.addEventListener('change', changed);
form.addEventListener('keydown', event => {
  if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    form.requestSubmit();
  }
});

restore();
refresh();

const MESSAGES = ['Waking up the server...', 'Warming up the video engine...', 'Loading fonts and themes...', 'Almost there...'];

async function serverIsUp() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  try {
    const response = await fetch(API + '/health', { cache: 'no-store', signal: controller.signal });
    return (await response.json()).ok === true;
  } catch (error) {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

async function wakeServer() {
  const started = Date.now();
  el('retry').hidden = true;
  const ticker = setInterval(() => {
    const seconds = (Date.now() - started) / 1000;
    if (seconds < 2) return;
    el('loaderHint').hidden = false;
    el('loaderText').textContent = MESSAGES[Math.min(MESSAGES.length - 1, Math.floor(seconds / 15))];
    // Approaches the end without claiming to be finished.
    el('loaderFill').style.width = `${95 * (1 - Math.exp(-seconds / 30))}%`;
  }, 250);

  let up = false;
  while (!up && Date.now() - started < 180000) {
    up = await serverIsUp();
    if (!up) await new Promise(resolve => setTimeout(resolve, 2500));
  }
  clearInterval(ticker);

  if (up) {
    el('loaderFill').style.width = '100%';
    el('loader').classList.add('done');
    updatePreview();
  } else {
    el('loaderText').textContent = 'The server did not answer.';
    el('retry').hidden = false;
  }
}

el('retry').addEventListener('click', wakeServer);
wakeServer();

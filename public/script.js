const el = id => document.getElementById(id);
const form = el('form');
let previewTimer;
let previewRequest;

el('watermark').value = localStorage.getItem('watermark') || '';

function settings() {
  return {
    text: el('text').value,
    theme: form.elements.theme.value,
    watermark: el('watermark').value,
    duration: Number(el('duration').value),
  };
}

function post(url, body, signal) {
  return fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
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
  const data = settings();
  if (!data.text.trim()) data.text = 'Your text appears here';
  try {
    const response = await post('/preview', data, previewRequest.signal);
    if (!response.ok) return;
    const url = URL.createObjectURL(await response.blob());
    const old = el('preview').src;
    el('preview').src = url;
    if (old) URL.revokeObjectURL(old);
  } catch (error) {
    // A newer keystroke replaced this request, or the server is offline.
  }
}

form.addEventListener('input', () => {
  el('count').textContent = `${el('text').value.length} / 1000`;
  el('seconds').textContent = `${el('duration').value} seconds`;
  clearTimeout(previewTimer);
  previewTimer = setTimeout(updatePreview, 350);
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (!el('text').value.trim()) return say('Please enter some text.', 'bad');

  localStorage.setItem('watermark', el('watermark').value.trim());
  el('go').disabled = true;
  el('go').textContent = 'Creating...';
  el('progress').hidden = false;
  el('result').hidden = true;
  say('Creating your video...');

  try {
    const response = await post('/generate-video', settings());
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    el('player').src = result.videoUrl + '?play=1';
    el('download').href = result.videoUrl;
    el('result').hidden = false;
    say('Your video is ready. It is removed from the server after 30 minutes.', 'good');
    el('download').click();
  } catch (error) {
    say(error.message || 'Something went wrong.', 'bad');
  } finally {
    el('go').disabled = false;
    el('go').textContent = 'Create video';
    el('progress').hidden = true;
  }
});

updatePreview();

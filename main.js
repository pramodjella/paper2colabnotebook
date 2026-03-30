/**
 * Paper2Notebook — Frontend Logic v2.0
 * Particle animation, SSE streaming, auto-preview, open-in-colab.
 */

// ── DOM references ──
const canvas = document.getElementById('particle-canvas');
const ctx = canvas.getContext('2d');

const form = document.getElementById('generate-form');
const arxivUrlInput = document.getElementById('arxiv-url');
const apiKeyInput = document.getElementById('api-key');
const toggleApiKeyBtn = document.getElementById('toggle-api-key');
const eyeIcon = document.getElementById('eye-icon');
const modeSelect = document.getElementById('mode-select');
const audienceSelect = document.getElementById('audience-select');
const generateBtn = document.getElementById('generate-btn');
const generateBtnText = document.getElementById('generate-btn-text');
const trySampleBtn = document.getElementById('try-sample-btn');
const urlValidationIcon = document.getElementById('url-validation-icon');

const errorMessage = document.getElementById('error-message');
const errorText = document.getElementById('error-text');

const progressSection = document.getElementById('progress-section');
const progressBar = document.getElementById('progress-bar');
const progressSteps = document.getElementById('progress-steps');

const previewSection = document.getElementById('preview-section');
const previewTitle = document.getElementById('preview-title');
const previewAuthors = document.getElementById('preview-authors');
const previewCategories = document.getElementById('preview-categories');
const previewAbstract = document.getElementById('preview-abstract');

const successSection = document.getElementById('success-section');
const successSubtitle = document.getElementById('success-subtitle');
const statCells = document.getElementById('stat-cells');
const statCode = document.getElementById('stat-code');
const statMarkdown = document.getElementById('stat-markdown');
const notebookPreview = document.getElementById('notebook-preview');
const downloadBtn = document.getElementById('download-btn');
const colabBtn = document.getElementById('colab-btn');
const newBtn = document.getElementById('new-btn');
const celebrationBurst = document.getElementById('celebration-burst');

const historyList = document.getElementById('history-list');

// ── State ──
let currentNotebook = null;
let currentMetadata = null;
let validationTimer = null;

// ── Sample papers (well-known, interesting papers) ──
const SAMPLE_PAPERS = [
  '1706.03762',  // Attention Is All You Need
  '2005.14165',  // GPT-3
  '2010.11929',  // ViT — An Image is Worth 16x16 Words
  '2302.13971',  // LLaMA
  '1810.04805',  // BERT
];

// =====================================================
// ── Particle Canvas Animation ──
// =====================================================

const particles = [];
const PARTICLE_COUNT = 60;
const CONNECTION_DISTANCE = 120;
const PARTICLE_SPEED = 0.3;

function resizeCanvas() {
  canvas.width = window.innerWidth;
  canvas.height = window.innerHeight;
}

function createParticle() {
  return {
    x: Math.random() * canvas.width,
    y: Math.random() * canvas.height,
    vx: (Math.random() - 0.5) * PARTICLE_SPEED,
    vy: (Math.random() - 0.5) * PARTICLE_SPEED,
    radius: Math.random() * 1.5 + 0.5,
    opacity: Math.random() * 0.4 + 0.1,
  };
}

function initParticles() {
  particles.length = 0;
  for (let i = 0; i < PARTICLE_COUNT; i++) {
    particles.push(createParticle());
  }
}

function drawParticles() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);

  // Draw connections
  for (let i = 0; i < particles.length; i++) {
    for (let j = i + 1; j < particles.length; j++) {
      const dx = particles[i].x - particles[j].x;
      const dy = particles[i].y - particles[j].y;
      const dist = Math.sqrt(dx * dx + dy * dy);

      if (dist < CONNECTION_DISTANCE) {
        const alpha = (1 - dist / CONNECTION_DISTANCE) * 0.08;
        ctx.strokeStyle = `hsla(250, 80%, 65%, ${alpha})`;
        ctx.lineWidth = 0.5;
        ctx.beginPath();
        ctx.moveTo(particles[i].x, particles[i].y);
        ctx.lineTo(particles[j].x, particles[j].y);
        ctx.stroke();
      }
    }
  }

  // Draw particles
  for (const p of particles) {
    ctx.fillStyle = `hsla(250, 70%, 70%, ${p.opacity})`;
    ctx.beginPath();
    ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2);
    ctx.fill();
  }
}

function updateParticles() {
  for (const p of particles) {
    p.x += p.vx;
    p.y += p.vy;

    if (p.x < 0 || p.x > canvas.width) p.vx *= -1;
    if (p.y < 0 || p.y > canvas.height) p.vy *= -1;
  }
}

function animateParticles() {
  updateParticles();
  drawParticles();
  requestAnimationFrame(animateParticles);
}

resizeCanvas();
initParticles();
animateParticles();
window.addEventListener('resize', () => {
  resizeCanvas();
  initParticles();
});

// =====================================================
// ── Initialize ──
// =====================================================

(function init() {
  const savedKey = localStorage.getItem('p2n_api_key');
  if (savedKey) apiKeyInput.value = savedKey;
  renderHistory();
})();

// =====================================================
// ── API key toggle ──
// =====================================================

toggleApiKeyBtn.addEventListener('click', () => {
  const isPassword = apiKeyInput.type === 'password';
  apiKeyInput.type = isPassword ? 'text' : 'password';
  // Swap SVG icon
  if (isPassword) {
    eyeIcon.innerHTML = `
      <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>
      <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>
      <line x1="1" y1="1" x2="23" y2="23"/>
    `;
  } else {
    eyeIcon.innerHTML = `
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
      <circle cx="12" cy="12" r="3"/>
    `;
  }
});

// ── Save API key on change ──
apiKeyInput.addEventListener('change', () => {
  if (apiKeyInput.value) {
    localStorage.setItem('p2n_api_key', apiKeyInput.value);
  }
});

// =====================================================
// ── URL Validation (debounced) ──
// =====================================================

const ARXIV_REGEX = /(?:arxiv\.org\/(?:abs|pdf|e-print)\/)?(\d{4}\.\d{4,5}(?:v\d+)?|[a-z-]+\/\d{7}(?:v\d+)?)/i;

function validateArxivInput(value) {
  const text = value.trim();
  if (!text) return null; // empty = no state
  return ARXIV_REGEX.test(text);
}

arxivUrlInput.addEventListener('input', () => {
  clearTimeout(validationTimer);
  const val = arxivUrlInput.value.trim();

  if (!val) {
    urlValidationIcon.className = 'url-validation-icon';
    return;
  }

  validationTimer = setTimeout(() => {
    const valid = validateArxivInput(val);
    urlValidationIcon.className = `url-validation-icon ${valid ? 'valid' : 'invalid'}`;
  }, 300);
});

// ── Auto-preview on paste ──
arxivUrlInput.addEventListener('paste', (e) => {
  // Wait for the paste to complete
  setTimeout(async () => {
    const val = arxivUrlInput.value.trim();
    if (validateArxivInput(val)) {
      urlValidationIcon.className = 'url-validation-icon valid';
      // Auto-preview if we have the value
      await autoPreview(val);
    }
  }, 50);
});

async function autoPreview(url) {
  try {
    urlValidationIcon.className = 'url-validation-icon loading';
    const response = await fetch('/api/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ arxivUrl: url }),
    });

    if (!response.ok) throw new Error('Preview failed');
    const data = await response.json();

    if (data.success && data.metadata) {
      showMetadataPreview(data.metadata);
      currentMetadata = data.metadata;
      urlValidationIcon.className = 'url-validation-icon valid';
    }
  } catch {
    urlValidationIcon.className = 'url-validation-icon valid'; // URL format is valid even if preview fails
  }
}

// =====================================================
// ── Try Sample Button ──
// =====================================================

trySampleBtn.addEventListener('click', () => {
  const randomPaper = SAMPLE_PAPERS[Math.floor(Math.random() * SAMPLE_PAPERS.length)];
  arxivUrlInput.value = randomPaper;
  urlValidationIcon.className = 'url-validation-icon valid';

  // Animate the input briefly
  arxivUrlInput.style.transition = 'background 0.3s ease';
  arxivUrlInput.style.background = 'hsla(250, 80%, 62%, 0.1)';
  setTimeout(() => {
    arxivUrlInput.style.background = '';
  }, 500);

  // Auto-preview
  autoPreview(randomPaper);
  arxivUrlInput.focus();
});

// =====================================================
// ── Form submission ──
// =====================================================

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  await generateNotebook();
});

// ── New button ──
newBtn.addEventListener('click', () => {
  resetUI();
  arxivUrlInput.value = '';
  urlValidationIcon.className = 'url-validation-icon';
  arxivUrlInput.focus();
});

// ── Download button ──
downloadBtn.addEventListener('click', () => {
  if (!currentNotebook || !currentMetadata) return;
  downloadNotebook(currentNotebook, currentMetadata.title || 'notebook');
});

// ── Open in Colab button ──
colabBtn.addEventListener('click', () => {
  if (!currentNotebook) return;
  openInColab(currentNotebook);
});

// =====================================================
// ── Main generate flow ──
// =====================================================

async function generateNotebook() {
  const arxivUrl = arxivUrlInput.value.trim();
  const apiKey = apiKeyInput.value.trim();
  const mode = modeSelect.value;
  const audience = audienceSelect.value;

  if (!arxivUrl) {
    showError('Please enter an ArXiv URL or paper ID.');
    return;
  }
  if (!apiKey) {
    showError('Please enter your Gemini API key.');
    return;
  }

  // Reset UI
  resetUI();
  setLoading(true);
  showProgress();

  try {
    const response = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ arxivUrl, apiKey, mode, audience }),
    });

    if (!response.ok) {
      const err = await response.json();
      throw new Error(err.error || `Server error: ${response.status}`);
    }

    // Read SSE stream
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop() || '';

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        const data = line.slice(6).trim();

        if (data === '[DONE]') continue;

        try {
          const event = JSON.parse(data);
          handleEvent(event);
        } catch {
          // Ignore parse errors for partial chunks
        }
      }
    }

  } catch (err) {
    showError(err.message);
  } finally {
    setLoading(false);
  }
}

// ── SSE event handler ──
function handleEvent(event) {
  switch (event.type) {
    case 'progress':
      updateProgress(event.step, event.message, event.progress);
      break;

    case 'metadata':
      showMetadataPreview(event.metadata);
      currentMetadata = event.metadata;
      break;

    case 'complete':
      currentNotebook = event.notebook;
      currentMetadata = event.metadata;
      showSuccess(event.notebook, event.metadata);
      saveToHistory(event.metadata);
      break;

    case 'error':
      showError(event.error);
      break;
  }
}

// ── Progress updates ──
function updateProgress(step, message, progress) {
  // Update progress bar
  progressBar.style.width = `${progress}%`;

  // Update step items
  const stepItems = progressSteps.querySelectorAll('.progress-step');
  stepItems.forEach((item) => {
    const itemStep = parseInt(item.dataset.step);
    const iconEl = item.querySelector('.step-icon');
    const textEl = item.querySelector('span:last-child');

    if (itemStep < step) {
      item.className = 'progress-step completed';
      iconEl.textContent = '✅';
    } else if (itemStep === step) {
      item.className = 'progress-step active pulse';
      iconEl.innerHTML = '<span class="step-spinner"></span>';
      textEl.textContent = message;
    } else {
      item.className = 'progress-step';
      iconEl.textContent = '⏳';
    }
  });

  // Special case for completion
  if (step === 7) {
    stepItems.forEach((item) => {
      item.className = 'progress-step completed';
      item.querySelector('.step-icon').textContent = '✅';
    });
  }
}

// ── Metadata preview ──
function showMetadataPreview(metadata) {
  previewTitle.textContent = metadata.title;
  previewAuthors.textContent = metadata.authors.join(', ');

  previewCategories.innerHTML = metadata.categories
    .map((c) => `<span class="category-badge">${c}</span>`)
    .join('');

  previewAbstract.textContent = metadata.abstract;

  previewSection.classList.add('visible');
}

// ── Success ──
function showSuccess(notebook, metadata) {
  const totalCells = notebook.cells.length;
  const codeCells = notebook.cells.filter((c) => c.cell_type === 'code').length;
  const mdCells = notebook.cells.filter((c) => c.cell_type === 'markdown').length;

  statCells.textContent = totalCells;
  statCode.textContent = codeCells;
  statMarkdown.textContent = mdCells;

  successSubtitle.textContent = `"${metadata.title}"`;

  // Render notebook preview
  notebookPreview.innerHTML = notebook.cells
    .map((cell) => {
      const typeBadge = cell.cell_type === 'code'
        ? '<span class="cell-type-badge code">Code</span>'
        : '<span class="cell-type-badge markdown">MD</span>';

      const source = Array.isArray(cell.source) ? cell.source.join('') : cell.source;
      const preview = source.substring(0, 120).replace(/[<>]/g, (c) => c === '<' ? '&lt;' : '&gt;');

      return `<div class="notebook-cell">${typeBadge}<span class="cell-preview-text">${preview}</span></div>`;
    })
    .join('');

  successSection.classList.add('visible');

  // Trigger confetti celebration
  triggerCelebration();

  // Animate stat values counting up
  animateCount(statCells, totalCells);
  animateCount(statCode, codeCells);
  animateCount(statMarkdown, mdCells);
}

// ── Celebration confetti ──
function triggerCelebration() {
  celebrationBurst.innerHTML = '';
  const colors = ['#7C5CFC', '#3DD68C', '#F59E0B', '#EC4899', '#06B6D4', '#8B5CF6'];

  for (let i = 0; i < 24; i++) {
    const piece = document.createElement('div');
    piece.className = 'confetti-piece';
    piece.style.background = colors[i % colors.length];
    piece.style.setProperty('--tx', `${(Math.random() - 0.5) * 200}px`);
    piece.style.setProperty('--ty', `${(Math.random() - 0.5) * 150}px`);
    piece.style.setProperty('--rot', `${Math.random() * 360}deg`);
    piece.style.animationDelay = `${Math.random() * 0.3}s`;
    piece.style.width = `${Math.random() * 6 + 4}px`;
    piece.style.height = `${Math.random() * 6 + 4}px`;
    piece.style.borderRadius = Math.random() > 0.5 ? '50%' : '2px';
    celebrationBurst.appendChild(piece);
  }
}

// ── Count-up animation ──
function animateCount(el, target) {
  let current = 0;
  const step = Math.ceil(target / 20);
  const interval = setInterval(() => {
    current = Math.min(current + step, target);
    el.textContent = current;
    if (current >= target) clearInterval(interval);
  }, 40);
}

// ── Download ──
function downloadNotebook(notebook, title) {
  const json = JSON.stringify(notebook, null, 1);
  const blob = new Blob([json], { type: 'application/x-ipynb+json' });
  const url = URL.createObjectURL(blob);

  const safeName = title.replace(/[^a-zA-Z0-9\s-]/g, '').replace(/\s+/g, '_').substring(0, 60);

  const a = document.createElement('a');
  a.href = url;
  a.download = `${safeName}.ipynb`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

// ── Open in Colab ──
function openInColab(notebook) {
  const json = JSON.stringify(notebook, null, 1);
  const blob = new Blob([json], { type: 'application/x-ipynb+json' });

  const safeName = (currentMetadata?.title || 'notebook')
    .replace(/[^a-zA-Z0-9\s-]/g, '')
    .replace(/\s+/g, '_')
    .substring(0, 60);

  // First download the file
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${safeName}.ipynb`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);

  // Inform the user
  alert("The notebook file has been downloaded!\n\nColab will now open in a new tab. In the Colab 'Open' dialog that appears, click on the 'Upload' tab and upload the file you just downloaded.");

  // Then open Colab main page which prompts the Open dialog
  setTimeout(() => {
    window.open('https://colab.research.google.com/', '_blank');
  }, 500);
}

// ── History ──
function saveToHistory(metadata) {
  const history = JSON.parse(localStorage.getItem('p2n_history') || '[]');
  history.unshift({
    title: metadata.title,
    arxivId: metadata.arxivId,
    date: new Date().toISOString(),
  });
  // Keep last 10
  localStorage.setItem('p2n_history', JSON.stringify(history.slice(0, 10)));
  renderHistory();
}

function renderHistory() {
  const history = JSON.parse(localStorage.getItem('p2n_history') || '[]');
  if (history.length === 0) {
    historyList.innerHTML = '<li class="empty-history">No notebooks generated yet</li>';
    return;
  }

  historyList.innerHTML = history
    .map((item) => {
      const date = new Date(item.date).toLocaleDateString();
      return `
        <li class="history-item" onclick="fillFromHistory('${item.arxivId}')">
          <span class="history-icon">📄</span>
          <div class="history-info">
            <div class="history-title">${item.title}</div>
            <div class="history-meta">${item.arxivId} · ${date}</div>
          </div>
        </li>
      `;
    })
    .join('');
}

// Make accessible from inline onclick
window.fillFromHistory = function (arxivId) {
  arxivUrlInput.value = arxivId;
  resetUI();
  urlValidationIcon.className = 'url-validation-icon valid';
  arxivUrlInput.focus();
  autoPreview(arxivId);
};

// ── UI helpers ──
function showError(message) {
  errorText.textContent = message;
  errorMessage.classList.add('visible');
}

function hideError() {
  errorMessage.classList.remove('visible');
}

function showProgress() {
  progressSection.classList.add('visible');
}

function setLoading(loading) {
  generateBtn.disabled = loading;
  if (loading) {
    generateBtnText.innerHTML = '<span class="spinner"></span> Generating…';
  } else {
    generateBtnText.textContent = 'Generate Notebook';
  }
}

function resetUI() {
  hideError();
  progressSection.classList.remove('visible');
  previewSection.classList.remove('visible');
  successSection.classList.remove('visible');
  progressBar.style.width = '0%';
  currentNotebook = null;
  currentMetadata = null;

  // Reset progress steps
  const stepItems = progressSteps.querySelectorAll('.progress-step');
  stepItems.forEach((item) => {
    item.className = 'progress-step';
    item.querySelector('.step-icon').textContent = '⏳';
  });
}

// Hermes v5.7 — Secured Local AI Frontend
(function() {
    const _origFetch = window.fetch.bind(window);
    window.fetch = function(input, init) {
        const url = typeof input === 'string' ? input : (input && input.url) || '';
        if (url.startsWith('/api/')) {
            const csrf = document.querySelector('meta[name="hermes-csrf"]')?.content || '';
            init = Object.assign({}, init);
            init.headers = Object.assign({}, init.headers || {}, { 'X-Hermes-Token': csrf });
        }
        return _origFetch(input, init);
    };
})();

function escapeHtml(str) {
    return String(str || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}


const state = {
    ollamaOnline: false,
    currentModel: '',
    models: [],
    isAdmin: false,
    history: [],
    voiceOutputEnabled: false,
    isRecording: false
};

// DOM refs
const $ = id => document.getElementById(id);

const adminBadge       = $('admin-badge');
const systemUser       = $('system-user');
const systemCwd        = $('system-cwd');
const ollamaBadge      = $('ollama-badge');
const currentModelEl   = $('current-model');
const modelSelect      = $('model-select');
const setModelBtn      = $('set-model-btn');
const modelSelectorSec = $('model-selector-section');
const pullSection      = $('pull-section');
const pullModelBtn     = $('pull-model-btn');
const pullProgress     = $('pull-progress');
const pullBar          = $('pull-bar');
const pullStatusText   = $('pull-status-text');
const messagesContainer= $('messages-container');
const chatInput        = $('chat-input');
const sendBtn          = $('send-btn');
const terminalBody     = $('terminal-body');
const clearConsoleBtn  = $('clear-console-btn');
const voiceInputBtn    = $('voice-input-btn');
const voiceOutputBtn   = $('voice-output-btn');
const speakerIcon      = $('speaker-icon');
const webcamVideo      = $('webcam-preview');
const cameraPlaceholder= $('camera-placeholder');
const toggleCameraBtn  = $('toggle-camera-btn');
const thinkingIndicator= $('thinking-indicator');
const dashDate         = $('dashboard-date');
const dashTime         = $('dashboard-time');
const weatherCity      = $('weather-city');
const weatherTemp      = $('weather-temp');
const cpuValue=$('cpu-value'), cpuBar=$('cpu-bar');
const ramValue=$('ram-value'), ramBar=$('ram-bar');
const diskValue=$('disk-value'),diskBar=$('disk-bar');
const aiCpuValue=$('ai-cpu-value'), aiGpuValue=$('ai-gpu-value'), aiRamValue=$('ai-ram-value');
const btnMinimize = $('btn-minimize');
const btnRestart = $('btn-restart');
const btnClose = $('btn-close');
const btnChats = $('btn-chats');
const chatsModal = $('chats-modal');
const closeChatsBtn = $('close-chats-btn');
const chatsList = $('chats-list');
const btnSettings = $('btn-settings');
const settingsModal = $('settings-modal');
const closeSettingsBtn = $('close-settings-btn');
const loginScreen = $('login-screen');
const loginBtn = $('login-btn');
const loginUsernameEl = $('login-username');
const loginPasswordEl = $('login-password');
const loginError = $('login-error');
const confirmModal = $('confirm-modal');
const confirmTitle = $('confirm-title');
const confirmMessage = $('confirm-message');
const confirmYes = $('confirm-yes');
const confirmNo = $('confirm-no');

let confirmResolve = null;
let ACCESS_LEVEL = 'restricted'; // default

const SPEAKER_MUTED  = "M4.27,3L3,4.27L7.73,9H3V15H7L12,20V13.27L16.25,17.53C15.58,18.04 14.83,18.46 14,18.7V20.77C15.38,20.44 16.63,19.78 17.68,18.95L20.73,22L22,20.73M19,12C19,12.94 18.8,13.82 18.46,14.64L19.97,16.15C20.62,14.91 21,13.5 21,12A9,9 0 0,0 12,3V5C15.86,5 19,8.14 19,12M12,5.83L14.83,8.66L12,5.83Z";
const SPEAKER_ACTIVE = "M14,3.23V5.29C16.89,6.15 19,8.83 19,12C19,15.17 16.89,17.85 14,18.71V20.77C18,19.86 21,16.28 21,12C21,7.72 18,4.14 14,3.23M16.5,12C16.5,10.23 15.5,8.71 14,7.97V16C15.5,15.29 16.5,13.77 16.5,12M3,9V15H7L12,20V4L7,9H3Z";

let webcamStream = null;

// ─────────────────────────────────────────────
// INIT
// ─────────────────────────────────────────────
async function init() {
    await checkLoginRequired();
    startClock();
    setupSpeech();
    setupEvents();
    await checkStatus();
    await updateWeather();
    await updateMetrics();
    await loadAccessLevel();
    setInterval(updateMetrics, 5000);
    setInterval(updateWeather, 600000);
}

// ─── Clock ───
function startClock() {
    const tick = () => {
        const n = new Date();
        dashDate.textContent = n.toLocaleDateString('tr-TR', { day:'numeric', month:'long', year:'numeric' });
        dashTime.textContent = n.toLocaleTimeString('tr-TR');
    };
    tick();
    setInterval(tick, 1000);
}

// ─── Status ───
async function checkStatus() {
    try {
        const s = await fetch('/api/status').then(r => r.json());
        state.isAdmin      = s.is_admin;
        state.ollamaOnline = s.ollama_online;
        state.currentModel = s.current_model;
        state.models       = s.models || [];

        if (s.hardware) {
            if (aiCpuValue) { aiCpuValue.textContent = s.hardware.cpu; aiCpuValue.style.fontSize = '10px'; }
            if (aiGpuValue) { aiGpuValue.textContent = s.hardware.gpu; aiGpuValue.style.fontSize = '10px'; }
            if (aiRamValue) { aiRamValue.textContent = s.hardware.ram; aiRamValue.style.fontSize = '10px'; }
        }

        adminBadge.textContent = s.is_admin ? 'ADMIN' : 'USER';
        adminBadge.className   = 'badge ' + (s.is_admin ? 'badge-admin' : 'badge-user');

        systemUser.textContent = s.username;
        systemCwd.textContent  = s.cwd;
        systemCwd.title        = s.cwd;

        window.__hermesHasCoderAccess = !!s.has_coder_access;
        const sbEngine = document.getElementById('sidebar-engine-select');
        const sbGemBox = document.getElementById('sidebar-gemini-box');
        const sbGemKey = document.getElementById('sidebar-gemini-key');
        if (sbEngine && s.ai_engine) {
            sbEngine.value = s.ai_engine;
            if (sbGemBox) sbGemBox.classList.toggle('hidden', s.ai_engine !== 'gemini');
        }
        if (sbGemKey) {
            sbGemKey.placeholder = s.has_gemini_key
                ? 'Kayıtlı API Key mevcut (güncellemek için girin)'
                : 'Google Gemini API Key...';
        }

        if (s.ollama_online) {
            ollamaBadge.textContent = 'ONLINE';
            ollamaBadge.className   = 'badge badge-online';
            currentModelEl.textContent = s.current_model || 'Yok';
            logTerminal(`[SYS] Ollama çevrimiçi. Model: ${s.current_model}`);

            if (s.models.length > 0) {
                populateModelSelect(s.models, s.current_model);
                modelSelectorSec.classList.remove('hidden');
                pullSection.classList.add('hidden');
            } else {
                // No models yet — show download section
                modelSelectorSec.classList.add('hidden');
                pullSection.classList.remove('hidden');
                logTerminal('[SYS] Hiç model bulunamadı. Lütfen model indirin.', 'info');
            }
        } else {
            ollamaBadge.textContent = 'OFFLINE';
            ollamaBadge.className   = 'badge badge-offline';
            currentModelEl.textContent = '-';
            logTerminal('[ERR] Ollama çevrimdışı veya henüz kurulmadı!', 'error');
        }
    } catch (e) {
        logTerminal(`[ERR] Durum alınamadı: ${e.message}`, 'error');
    }
}

function populateModelSelect(models, current) {
    modelSelect.innerHTML = '';
    models.forEach(m => {
        const lower = String(m || '').toLowerCase();
        const isCoder = lower.includes('qwen2.5-coder') || lower.includes('coder');
        if (isCoder && !window.__hermesHasCoderAccess) return;
        const opt = document.createElement('option');
        opt.value = m;
        opt.textContent = typeof window.formatModelName === 'function' ? window.formatModelName(m) : m;
        if (m === current) opt.selected = true;
        modelSelect.appendChild(opt);
    });
}

// ─── Weather ───
async function updateWeather() {
    try {
        const d = await fetch('/api/weather').then(r => r.json());
        weatherCity.textContent = d.city;
        weatherTemp.textContent = `${d.temp}°C, ${d.desc}`;
    } catch {}
}

// ─── Metrics ───
async function updateMetrics() {
    try {
        const s = await fetch('/api/system-stats').then(r => r.json());
        cpuValue.textContent = `${s.cpu}%`;  cpuBar.style.width  = `${s.cpu}%`;
        ramValue.textContent = `${s.ram}%`;  ramBar.style.width  = `${s.ram}%`;
        diskValue.textContent= `${s.disk}%`; diskBar.style.width = `${s.disk}%`;
    } catch {}
}

// ─── Speech Recognition ───
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognizer = null;

function setupSpeech() {
    if (SR) {
        recognizer = new SR();
        recognizer.lang = 'tr-TR';
        recognizer.interimResults = false;

        recognizer.onstart = () => {
            state.isRecording = true;
            voiceInputBtn.classList.add('recording');
            logTerminal('[SYS] Ses tanıma aktif. Konuşun...');
        };
        recognizer.onresult = e => {
            const text = e.results[0][0].transcript;
            chatInput.value = text;
            autoResizeTextarea();
            logTerminal(`[SES] Algılanan: "${text}"`);
            setTimeout(sendMessage, 600);
        };
        recognizer.onerror = e => {
            logTerminal(`[ERR] Ses hatası: ${e.error}`, 'error');
            stopRecording();
        };
        recognizer.onend = stopRecording;
    } else {
        voiceInputBtn.style.opacity = '.3';
        voiceInputBtn.title = 'Tarayıcı ses tanımayı desteklemiyor';
    }
}

function stopRecording() {
    state.isRecording = false;
    voiceInputBtn.classList.remove('recording');
}

// ─── Speech Synthesis ───
function speak(text) {
    if (!state.voiceOutputEnabled || !window.speechSynthesis) return;
    const clean = text
        .replace(/<[^>]+>/g,'')
        .replace(/```[\s\S]*?```/g,'')
        .replace(/`[^`]+`/g,'')
        .replace(/\*\*/g,'').trim();
    if (!clean) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(clean);
    u.lang = 'tr-TR';
    const v = window.speechSynthesis.getVoices().find(v => v.lang.startsWith('tr'));
    if (v) u.voice = v;
    u.rate = 1.05;
    window.speechSynthesis.speak(u);
}

// ─── Webcam frame capture ───
function captureFrame() {
    if (!webcamStream || !webcamVideo || webcamVideo.classList.contains('hidden')) return null;
    try {
        const c = document.createElement('canvas');
        c.width  = webcamVideo.videoWidth  || 320;
        c.height = webcamVideo.videoHeight || 240;
        c.getContext('2d').drawImage(webcamVideo, 0, 0, c.width, c.height);
        return c.toDataURL('image/jpeg', 0.72);
    } catch { return null; }
}

// ─── Terminal logging ───
function logTerminal(text, type = 'info') {
    const d = document.createElement('div');
    d.className = `terminal-line ${type}-line`;
    if (type === 'command') {
        d.textContent = `> ${text}`;
    } else if (type === 'output') {
        const p = document.createElement('pre');
        p.textContent = text;
        d.appendChild(p);
    } else {
        d.textContent = type === 'error' ? `[ERR] ${text}` : text;
    }
    terminalBody.appendChild(d);
    terminalBody.scrollTop = terminalBody.scrollHeight;
}

// ─── Events ───
function setupEvents() {
    window.addEventListener('keydown', (e) => {
        if (e.key === 'F11') {
            e.preventDefault();
            if (window.pywebview && window.pywebview.api) {
                window.pywebview.api.toggle_fullscreen();
            } else {
                if (!document.fullscreenElement) {
                    document.documentElement.requestFullscreen().catch(() => {});
                } else {
                    document.exitFullscreen();
                }
            }
        }
    });

    sendBtn.addEventListener('click', sendMessage);
    chatInput.addEventListener('keydown', e => {
        if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
    });
    chatInput.addEventListener('input', autoResizeTextarea);

    clearConsoleBtn.addEventListener('click', () => {
        terminalBody.innerHTML = '<div class="terminal-line system-line">[SYS] Konsol temizlendi.</div>';
    });

    // Set model
    setModelBtn && setModelBtn.addEventListener('click', async () => {
        const m = modelSelect.value;
        if (!m) return;
        await fetch('/api/save-config', {
            method:'POST', headers:{'Content-Type':'application/json'},
            body: JSON.stringify({ model: m })
        });
        state.currentModel = m;
        currentModelEl.textContent = m;
        logTerminal(`[SYS] Model değiştirildi: ${m}`);
    });

    // Pull model
    pullModelBtn && pullModelBtn.addEventListener('click', async () => {
        pullModelBtn.disabled = true;
        pullProgress.classList.remove('hidden');
        pullBar.style.width = '5%';
        pullStatusText.textContent = 'İndirme başlıyor...';
        logTerminal('[SYS] llama3.1 modeli indiriliyor (~5GB)... Bu biraz sürebilir.');

        try {
            const resp = await fetch('/api/pull-model', {
                method:'POST', headers:{'Content-Type':'application/json'},
                body: JSON.stringify({ model: 'llama3.1' })
            });
            const reader = resp.body.getReader();
            const dec = new TextDecoder();
            let buf = '';
            while (true) {
                const { value, done } = await reader.read();
                if (done) break;
                buf += dec.decode(value, { stream: true });
                const lines = buf.split('\n\n');
                buf = lines.pop();
                for (const line of lines) {
                    if (!line.startsWith('data: ')) continue;
                    try {
                        const d = JSON.parse(line.slice(6));
                        if (d.total && d.completed) {
                            const pct = Math.round((d.completed / d.total) * 100);
                            pullBar.style.width = `${pct}%`;
                            pullStatusText.textContent = `${d.status || 'İndiriliyor'} — %${pct}`;
                        } else if (d.status) {
                            pullStatusText.textContent = d.status;
                        }
                        if (d.done) {
                            pullBar.style.width = '100%';
                            pullStatusText.textContent = 'Tamamlandı!';
                            logTerminal('[SYS] Model başarıyla indirildi!', 'success');
                            setTimeout(() => checkStatus(), 1500);
                        }
                    } catch {}
                }
            }
        } catch (e) {
            logTerminal(`[ERR] İndirme hatası: ${e.message}`, 'error');
        } finally {
            pullModelBtn.disabled = false;
        }
    });

    // Camera toggle
    toggleCameraBtn.addEventListener('click', async () => {
        if (webcamStream) {
            webcamStream.getTracks().forEach(t => t.stop());
            webcamStream = null;
            webcamVideo.srcObject = null;
            webcamVideo.classList.add('hidden');
            cameraPlaceholder.classList.remove('hidden');
            toggleCameraBtn.textContent = 'Kamerayı Aç';
            toggleCameraBtn.className = 'btn btn-secondary';
            logTerminal('[SYS] Kamera kapatıldı.');
        } else {
            toggleCameraBtn.textContent = 'Bağlanıyor...';
            try {
                webcamStream = await navigator.mediaDevices.getUserMedia({ video: { width:400, height:300 } });
                webcamVideo.srcObject = webcamStream;
                webcamVideo.classList.remove('hidden');
                cameraPlaceholder.classList.add('hidden');
                toggleCameraBtn.textContent = 'Kamerayı Kapat';
                toggleCameraBtn.className = 'btn btn-primary';
                logTerminal('[SYS] Kamera aktif. Hermes sizi görebilir.');
            } catch (e) {
                alert('Kamera erişimi reddedildi: ' + e.message);
                toggleCameraBtn.textContent = 'Kamerayı Aç';
                toggleCameraBtn.className = 'btn btn-secondary';
            }
        }
    });

    // Voice input
    voiceInputBtn.addEventListener('click', () => {
        if (!recognizer) return;
        if (state.isRecording) { recognizer.stop(); stopRecording(); }
        else { try { recognizer.start(); } catch {} }
    });

    // Voice output toggle
    voiceOutputBtn.addEventListener('click', () => {
        state.voiceOutputEnabled = !state.voiceOutputEnabled;
        if (state.voiceOutputEnabled) {
            voiceOutputBtn.classList.add('status-active');
            speakerIcon.querySelector('path').setAttribute('d', SPEAKER_ACTIVE);
            speak('Sesli yanıt aktif.');
            logTerminal('[SYS] Sesli yanıt açıldı.');
        } else {
            voiceOutputBtn.classList.remove('status-active');
            speakerIcon.querySelector('path').setAttribute('d', SPEAKER_MUTED);
            window.speechSynthesis.cancel();
            logTerminal('[SYS] Sesli yanıt kapatıldı.');
        }
    });

    if (window.speechSynthesis) {
        window.speechSynthesis.getVoices();
        window.speechSynthesis.onvoiceschanged = () => window.speechSynthesis.getVoices();
    }

    // ── Power buttons ──
    btnMinimize && btnMinimize.addEventListener('click', () => {
        if (window.pywebview && window.pywebview.api) window.pywebview.api.minimize();
    });

    btnClose && btnClose.addEventListener('click', async () => {
        await saveCurrentChat();
        if (window.pywebview && window.pywebview.api) window.pywebview.api.close();
    });

    btnRestart && btnRestart.addEventListener('click', async () => {
        await saveCurrentChat();
        if (window.pywebview && window.pywebview.api) window.pywebview.api.restart();
    });

    // ── Chats Modal ──
    btnChats && btnChats.addEventListener('click', openChatsModal);
    closeChatsBtn && closeChatsBtn.addEventListener('click', () => chatsModal.classList.add('hidden'));
    chatsModal && chatsModal.addEventListener('click', e => { if (e.target === chatsModal) chatsModal.classList.add('hidden'); });

    // ── Settings Modal ──
    btnSettings && btnSettings.addEventListener('click', openSettingsModal);
    closeSettingsBtn && closeSettingsBtn.addEventListener('click', () => settingsModal.classList.add('hidden'));
    settingsModal && settingsModal.addEventListener('click', e => { if (e.target === settingsModal) settingsModal.classList.add('hidden'); });

    // Settings tabs
    document.querySelectorAll('.settings-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.settings-tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.settings-tab-content').forEach(c => c.classList.remove('active'));
            tab.classList.add('active');
            const tabId = 'tab-' + tab.dataset.tab;
            const tabContent = document.getElementById(tabId);
            if (tabContent) tabContent.classList.add('active');
            // Load ollama version when About tab is opened
            if (tab.dataset.tab === 'about') loadOllamaVersion();
        });
    });

    // Login toggle
    const loginToggle = $('login-enabled-toggle');
    loginToggle && loginToggle.addEventListener('change', () => {
        const form = $('login-credentials-form');
        if (loginToggle.checked) form.classList.remove('hidden');
        else form.classList.add('hidden');
    });

    // Save Security
    const saveSecBtn = $('save-security-btn');
    saveSecBtn && saveSecBtn.addEventListener('click', async () => {
        const enabled = $('login-enabled-toggle').checked;
        const username = $('set-username').value.trim();
        const password = $('set-password').value;
        const password2 = $('set-password2').value;
        const errEl = $('password-error');
        const msgEl = $('security-save-msg');

        if (enabled && password !== password2) {
            errEl.classList.remove('hidden');
            return;
        }
        errEl.classList.add('hidden');

        const payload = { login_enabled: enabled };
        if (enabled && username) payload.username = username;
        if (enabled && password) payload.password = password;

        const r = await fetch('/api/save-settings', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(payload) });
        const d = await r.json();
        if (d.status === 'success') {
            msgEl.classList.remove('hidden');
            setTimeout(() => msgEl.classList.add('hidden'), 2500);
        }
    });

    // Save Privacy
    const savePrivBtn = $('save-privacy-btn');
    savePrivBtn && savePrivBtn.addEventListener('click', async () => {
        const level = document.querySelector('input[name="access_level"]:checked')?.value || 'restricted';
        ACCESS_LEVEL = level;
        const r = await fetch('/api/save-settings', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ access_level: level }) });
        const d = await r.json();
        const msgEl = $('privacy-save-msg');
        if (d.status === 'success') {
            msgEl.classList.remove('hidden');
            setTimeout(() => msgEl.classList.add('hidden'), 2500);
        }
    });

    // Confirm modal buttons
    confirmYes && confirmYes.addEventListener('click', () => {
        confirmModal.classList.add('hidden');
        if (confirmResolve) { confirmResolve(true); confirmResolve = null; }
    });
    confirmNo && confirmNo.addEventListener('click', () => {
        confirmModal.classList.add('hidden');
        if (confirmResolve) { confirmResolve(false); confirmResolve = null; }
    });

    // Login button
    loginBtn && loginBtn.addEventListener('click', attemptLogin);
    loginPasswordEl && loginPasswordEl.addEventListener('keydown', e => { if (e.key === 'Enter') attemptLogin(); });
}

// ─── Login ───
async function checkLoginRequired() {
    try {
        const r = await fetch('/api/check-login-required');
        const d = await r.json();
        if (d.login_required) {
            loginScreen.classList.remove('hidden');
        }
    } catch {}
}

async function attemptLogin() {
    const u = loginUsernameEl.value.trim();
    const p = loginPasswordEl.value;
    try {
        const r = await fetch('/api/verify-login', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ username: u, password: p }) });
        const d = await r.json();
        if (d.status === 'success') {
            loginScreen.classList.add('hidden');
        } else {
            loginError.classList.remove('hidden');
            loginPasswordEl.value = '';
        }
    } catch {
        loginError.classList.remove('hidden');
    }
}

// ─── Access Level ───
async function loadAccessLevel() {
    try {
        const r = await fetch('/api/get-settings');
        const d = await r.json();
        ACCESS_LEVEL = d.access_level || 'restricted';
    } catch {}
}

// Show a confirm dialog, returns Promise<boolean>
function showConfirm(title, message) {
    confirmTitle.textContent = title;
    confirmMessage.textContent = message;
    confirmModal.classList.remove('hidden');
    return new Promise(resolve => { confirmResolve = resolve; });
}

// ─── Settings Modal ───
async function openSettingsModal() {
    settingsModal.classList.remove('hidden');
    try {
        const r = await fetch('/api/get-settings');
        const d = await r.json();
        const toggle = $('login-enabled-toggle');
        if (toggle) {
            toggle.checked = d.login_enabled;
            if (d.login_enabled) $('login-credentials-form').classList.remove('hidden');
        }
        if (d.username) { const el = $('set-username'); if (el) el.value = d.username; }
        ACCESS_LEVEL = d.access_level || 'restricted';
        const radio = document.getElementById(`access-${ACCESS_LEVEL}`);
        if (radio) radio.checked = true;
        if (d.ai_engine && document.getElementById('set-ai-engine')) {
            document.getElementById('set-ai-engine').value = d.ai_engine;
        }
        const gemEl = document.getElementById('set-gemini-key');
        if (gemEl) {
            gemEl.value = '';
            gemEl.placeholder = d.has_gemini_key
                ? 'Kayıtlı API anahtarı mevcut (değiştirmek için yenisini girin)...'
                : "AI Studio'dan aldığınız API Key...";
        }
        updateEngineVisibility();
        loadSubscriptionUI();
    } catch {}
}

async function loadOllamaVersion() {
    const el = $('ollama-version-text');
    if (!el) return;
    try {
        const r = await fetch('/api/ollama-version');
        const d = await r.json();
        el.textContent = d.version || 'Bilinmiyor';
    } catch {
        el.textContent = 'Bağlanamadı';
    }
}

// ─── Chats Modal ───
async function openChatsModal() {
    chatsModal.classList.remove('hidden');
    chatsList.innerHTML = '<div style="text-align:center;color:var(--text-muted);padding:20px;">Yükleniyor...</div>';
    try {
        const r = await fetch('/api/load-chats');
        const chats = await r.json();
        if (!chats.length) {
            chatsList.innerHTML = '<div style="text-align:center;color:var(--text-muted);padding:20px;">Henüz kayıtlı sohbet yok.</div>';
            return;
        }
        chatsList.innerHTML = '';
        chats.forEach(chat => {
            const item = document.createElement('div');
            item.className = 'chat-item';
            item.innerHTML = `
                <div class="chat-item-icon">
                    <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M20,2H4A2,2 0 0,0 2,4V22L6,18H20A2,2 0 0,0 22,16V4A2,2 0 0,0 20,2Z"/></svg>
                </div>
                <div class="chat-item-info">
                    <div class="chat-item-title">${escapeHtml(chat.title || 'Sohbet')}</div>
                    <div class="chat-item-date">${chat.date || ''}</div>
                </div>
                <button class="chat-item-del" data-id="${chat.id}" title="Sil">
                    <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor"><path d="M19,4H15.5L14.5,3H9.5L8.5,4H5V6H19M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19Z"/></svg>
                </button>
            `;

            // Load chat on click (except delete btn)
            item.addEventListener('click', e => {
                if (e.target.closest('.chat-item-del')) return;
                loadChat(chat);
                chatsModal.classList.add('hidden');
            });

            // Delete btn
            item.querySelector('.chat-item-del').addEventListener('click', async e => {
                e.stopPropagation();
                await fetch('/api/delete-chat', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({ id: chat.id }) });
                item.remove();
                if (!chatsList.children.length) chatsList.innerHTML = '<div style="text-align:center;color:var(--text-muted);padding:20px;">Henüz kayıtlı sohbet yok.</div>';
            });

            chatsList.appendChild(item);
        });
    } catch {
        chatsList.innerHTML = '<div style="text-align:center;color:var(--status-error);padding:20px;">Sohbetler yüklenemedi.</div>';
    }
}

function loadChat(chat) {
    // Clear current messages
    messagesContainer.innerHTML = '';
    state.history = chat.history || [];
    state.history.forEach(msg => {
        if (msg.role === 'user') appendMessage('user', formatText(msg.content));
        else if (msg.role === 'assistant') appendMessage('model', formatText(msg.content));
    });
    appendMessage('system', `<p>📂 <strong>${escapeHtml(chat.title)}</strong> sohbeti yüklendi (${chat.date})</p>`);
    logTerminal(`[SYS] Geçmiş sohbet yüklendi: ${chat.title}`);
}

function escapeHtml(str) {
    return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

// ─── Save current chat ───
async function saveCurrentChat() {
    if (!state.history || !state.history.length) return;
    try {
        await fetch('/api/save-chat', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ history: state.history })
        });
    } catch {}
}

// Auto-save on page unload (when window closes)
window.addEventListener('beforeunload', () => {
    if (state.history && state.history.length) {
        navigator.sendBeacon('/api/save-chat', JSON.stringify({ history: state.history }));
    }
});

// ─── Chat ───
function autoResizeTextarea() {
    chatInput.style.height = 'auto';
    chatInput.style.height = chatInput.scrollHeight + 'px';
}

function appendMessage(sender, html) {
    const wrap = document.createElement('div');
    wrap.className = `message ${sender}-message`;
    const content = document.createElement('div');
    content.className = 'message-content';
    content.innerHTML = html;
    wrap.appendChild(content);
    messagesContainer.appendChild(wrap);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
    return content;
}

function formatText(text) {
    if (!text) return '';
    let s = text
        .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
        .replace(/"/g,'&quot;').replace(/'/g,'&#039;');
    s = s.replace(/```([\s\S]*?)```/g, (_,c) =>
        `<pre style="background:rgba(0,0,0,.4);padding:10px;border-radius:6px;font-family:var(--font-mono);font-size:12px;margin:8px 0;border:1px solid var(--border-color);overflow-x:auto;white-space:pre-wrap;">${c.trim()}</pre>`);
    s = s.replace(/`([^`]+)`/g,'<code style="background:rgba(0,0,0,.25);padding:2px 5px;border-radius:4px;font-family:var(--font-mono);font-size:12px;color:var(--accent-cyan);">$1</code>');
    s = s.replace(/\*\*([\s\S]*?)\*\*/g,'<strong>$1</strong>');
    s = s.replace(/\n/g,'<br>');
    return `<p>${s}</p>`;
}

async function sendMessage() {
    const text = chatInput.value.trim();
    if (!text) return;

    // /admin komutu
    if (text === '/admin' || text.startsWith('/admin ')) {
        chatInput.value = '';
        let code = text.slice(6).trim();
        if (!code) {
            code = prompt('Admin Giriş Kodunu Girin:') || '';
        }
        if (!code) return;
        try {
            const r = await fetch('/api/admin/auth', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({code})
            });
            const d = await r.json();
            if (r.ok) {
                const consoleEl = document.querySelector('.console-section');
                if (consoleEl) consoleEl.style.display = 'flex';
                appendMessage('system', `<span style="color:#00ffcc">✓ ${escapeHtml(d.message)}</span>`);
                logTerminal('[ADMIN] Admin modu aktif edildi. Console Log, /god ve /kill açıldı.', 'info');
            } else {
                appendMessage('system', `<span style="color:#ff5555">✗ ${escapeHtml(d.message)}</span>`);
            }
        } catch (err) {
            appendMessage('system', `<span style="color:#ff5555">✗ Admin doğrulama hatası.</span>`);
        }
        return;
    }

    if (!state.ollamaOnline) {
        alert('Ollama çalışmıyor! Lütfen önce Ollama\'yı başlatın ve bir model indirin.');
        return;
    }
    if (state.isRecording && recognizer) { recognizer.stop(); stopRecording(); }

    const frame = captureFrame();
    chatInput.value = '';
    chatInput.style.height = 'auto';
    chatInput.disabled = true;
    sendBtn.disabled = true;
    thinkingIndicator.classList.remove('hidden');

    appendMessage('user', formatText(text));
    const bubble = appendMessage('model', '<span style="color:var(--text-muted)">⚡ Düşünüyor...</span>');

    logTerminal(`[SYS] İstek gönderildi.`);
    if (frame) logTerminal('[SYS] Kamera görüntüsü eklendi.');

    let modelText = '';

    try {
        const resp = await fetch('/api/chat', {
            method:'POST',
            headers:{'Content-Type':'application/json'},
            body: JSON.stringify({ message: text, history: state.history, camera_image: frame })
        });

        if (!resp.ok) {
            const rawErr = await resp.text();
            let errMsg = `HTTP ${resp.status}`;
            try {
                const errJson = JSON.parse(rawErr);
                if (errJson && errJson.message) errMsg = errJson.message;
            } catch {
                if (rawErr && !rawErr.trim().startsWith('<')) errMsg = rawErr.slice(0, 200);
            }
            throw new Error(errMsg);
        }

        const reader = resp.body.getReader();
        const dec = new TextDecoder();
        let buf = '';

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buf += dec.decode(value, { stream: true });
            const lines = buf.split('\n\n');
            buf = lines.pop();

            for (const line of lines) {
                if (!line.startsWith('data: ')) continue;
                try {
                    const d = JSON.parse(line.slice(6));

                    // Backend sends {status: 'chunk', content: '...'} or {status: 'done'}
                    if (d.status === 'chunk' || d.type === 'text') {
                        modelText += d.content;
                        bubble.innerHTML = formatText(modelText);
                        messagesContainer.scrollTop = messagesContainer.scrollHeight;
                    }
                    else if (d.status === 'done' || d.type === 'done') {
                        if (d.history) state.history = d.history;
                        logTerminal('[SYS] Görev tamamlandı.');
                        loadSubscriptionUI();
                        if (text.trim().toLowerCase() === '/god' || text.trim().toLowerCase() === '//god') {
                            loadStatus();
                        }
                        speak(modelText);
                    }
                    else if (d.status === 'error' || d.type === 'error') {
                        const errMsg = d.message || d.content || 'Bilinmeyen hata';
                        logTerminal(`[ERR] ${errMsg}`, 'error');
                        bubble.innerHTML = `<span style="color:var(--status-error)">${escapeHtml(errMsg)}</span>`;
                    }
                    else if (d.type === 'tool_call') {
                        logTerminal(`Araç: ${d.name}`, 'thought');
                        if (d.name === 'execute_command') {
                            logTerminal(d.args.command, 'command');
                            // Kısıtlı Erişim: komut çalıştırmadan önce onay iste
                            if (ACCESS_LEVEL === 'restricted') {
                                const confirmed = await showConfirm(
                                    'Komut Onayı Gerekli',
                                    `Hermes şu komutu çalıştırmak istiyor:\n\n${d.args?.command || 'Bilinmeyen komut'}`
                                );
                                if (!confirmed) {
                                    logTerminal('[SYS] Komut kullanıcı tarafından iptal edildi.', 'info');
                                }
                            }
                        }
                        else if (d.name === 'read_file')  logTerminal(`Okuyor: ${d.args.path}`, 'info');
                        else if (d.name === 'write_file') logTerminal(`Yazıyor: ${d.args.path}`, 'info');
                        else if (d.name === 'capture_screen')  logTerminal('Ekran görüntüsü alınıyor...', 'info');
                        else if (d.name === 'capture_camera')  logTerminal('Kamera görüntüsü alınıyor...', 'info');
                    }
                    else if (d.type === 'tool_response') {
                        const r = d.response;
                        if (d.name === 'execute_command') {
                            r.status === 'success' ? logTerminal(r.output, 'output') : logTerminal(r.error || r.output, 'error');
                        } else if (d.name === 'read_file') {
                            r.status === 'success' ? logTerminal(r.content, 'output') : logTerminal(r.error, 'error');
                        } else if (d.name === 'write_file' || d.name === 'capture_screen' || d.name === 'capture_camera') {
                            r.status === 'success' ? logTerminal(r.message, 'success') : logTerminal(r.error, 'error');
                        }
                    }
                } catch {}
            }
        }
    } catch (e) {
        bubble.innerHTML = `<span style="color:var(--status-error)">${e.message}</span>`;
        logTerminal(`[ERR] ${e.message}`, 'error');
    } finally {
        chatInput.disabled = false;
        sendBtn.disabled = false;
        thinkingIndicator.classList.add('hidden');
        chatInput.focus();
    }
}

window.addEventListener('DOMContentLoaded', init);
    // === SUBSCRIPTION, TOKEN & BIONIC AI LOGIC ===
    async function loadSubscriptionUI() {
        try {
            const r = await fetch('/api/subscription');
            if (!r.ok) return;
            const sub = await r.json();
            const isGod = !!(sub.god_mode || sub.unlimited);
            window.__hermesHasCoderAccess = !!(sub.has_coder_access || isGod || sub.plan === 'coder');

            const planName = sub.plan_info ? sub.plan_info.name : 'Hermes Free';
            const remaining = Number(sub.tokens_remaining || 0);
            const limit = Math.max(1, Number(sub.token_limit || 15000));
            const pct = isGod ? 100 : Math.max(0, Math.min(100, Math.round((remaining / limit) * 100)));

            const pill = document.getElementById('header-token-badge');
            if (pill) {
                pill.textContent = isGod
                    ? '💎 GOD MODE • Sınırsız Token'
                    : `💎 ${planName.replace('Hermes ', '')} • ${remaining.toLocaleString('tr-TR')} Token`;
            }

            const badge = document.getElementById('sub-plan-badge');
            if (badge) badge.textContent = isGod ? 'Hermes GOD MODE (Tüm Planlar)' : planName;

            const tokText = document.getElementById('sub-token-text');
            if (tokText) {
                tokText.textContent = isGod
                    ? 'Sınırsız / Sınırsız Token'
                    : `${remaining.toLocaleString('tr-TR')} / ${limit.toLocaleString('tr-TR')} Token`;
            }

            const tokBar = document.getElementById('sub-token-bar');
            if (tokBar) tokBar.style.width = `${pct}%`;

            document.querySelectorAll('.sub-plan-card').forEach(card => {
                card.classList.toggle('active-plan', isGod || card.dataset.plan === sub.plan);
            });
        } catch {}
    }

    function updateEngineVisibility() {
        const engineSelect = document.getElementById('set-ai-engine');
        const geminiKeyGroup = document.getElementById('gemini-key-group');
        if (!engineSelect) return;
        if (geminiKeyGroup) geminiKeyGroup.style.display = engineSelect.value === 'gemini' ? 'block' : 'none';
    }

    const engineSelect = document.getElementById('set-ai-engine');
    if (engineSelect) {
        engineSelect.addEventListener('change', updateEngineVisibility);
    }

    const saveAiBtn = document.getElementById('save-ai-settings');
    if (saveAiBtn) {
        saveAiBtn.addEventListener('click', async () => {
            const engine = document.getElementById('set-ai-engine').value;
            const key = document.getElementById('set-gemini-key').value;
            try {
                const res = await fetch('/api/save-settings', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        ai_engine: engine,
                        gemini_api_key: key
                    })
                });
                if (res.ok) {
                    const msg = document.getElementById('ai-save-msg');
                    msg.classList.remove('hidden');
                    setTimeout(() => msg.classList.add('hidden'), 3000);
                }
            } catch (err) {}
        });
    }

    const headerTokenBadge = document.getElementById('header-token-badge');
    if (headerTokenBadge) {
        headerTokenBadge.addEventListener('click', async () => {
            await openSettingsModal();
            document.querySelectorAll('.settings-tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.settings-tab-content').forEach(c => c.classList.remove('active'));
            const subTab = document.querySelector('.settings-tab[data-tab="subscription"]');
            const subContent = document.getElementById('tab-subscription');
            if (subTab) subTab.classList.add('active');
            if (subContent) subContent.classList.add('active');
        });
    }

    const redeemGiftBtn = document.getElementById('redeem-gift-btn');
    const giftCodeInput = document.getElementById('gift-code-input');
    async function submitGiftCode() {
        const msgEl = document.getElementById('gift-code-msg');
        const code = giftCodeInput ? giftCodeInput.value.trim() : '';
        if (!code) {
            if (msgEl) {
                msgEl.textContent = 'Lütfen bir hediye kodu girin.';
                msgEl.style.color = '#ff5555';
                msgEl.classList.remove('hidden');
            }
            return;
        }
        try {
            const r = await fetch('/api/subscription/redeem', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({code})
            });
            const d = await r.json();
            if (msgEl) {
                msgEl.textContent = d.message || '';
                msgEl.style.color = r.ok ? '#00ffcc' : '#ff5555';
                msgEl.classList.remove('hidden');
            }
            if (r.ok && giftCodeInput) giftCodeInput.value = '';
            await loadSubscriptionUI();
            await loadStatus();
        } catch (err) {
            if (msgEl) {
                msgEl.textContent = 'Bağlantı hatası: ' + (err && err.message ? err.message : 'Kod doğrulanamadı');
                msgEl.style.color = '#ff5555';
                msgEl.classList.remove('hidden');
            }
        }
    }
    if (redeemGiftBtn) {
        redeemGiftBtn.addEventListener('click', submitGiftCode);
    }
    if (giftCodeInput) {
        giftCodeInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                submitGiftCode();
            }
        });
    }

    const sbEngineSelect = document.getElementById('sidebar-engine-select');
    const sbGeminiBox = document.getElementById('sidebar-gemini-box');
    const sbSaveGeminiBtn = document.getElementById('sidebar-save-gemini-btn');
    if (sbEngineSelect) {
        sbEngineSelect.addEventListener('change', async () => {
            const eng = sbEngineSelect.value;
            if (sbGeminiBox) sbGeminiBox.classList.toggle('hidden', eng !== 'gemini');
            const setEng = document.getElementById('set-ai-engine');
            if (setEng) { setEng.value = eng; updateEngineVisibility(); }
            if (eng === 'ollama') {
                try {
                    await fetch('/api/save-settings', {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({ ai_engine: 'ollama' })
                    });
                } catch {}
            }
        });
    }
    if (sbSaveGeminiBtn) {
        sbSaveGeminiBtn.addEventListener('click', async () => {
            const keyInput = document.getElementById('sidebar-gemini-key');
            const msgEl = document.getElementById('sidebar-gemini-msg');
            const key = keyInput ? keyInput.value.trim() : '';
            try {
                const res = await fetch('/api/save-settings', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ ai_engine: 'gemini', gemini_api_key: key })
                });
                if (res.ok) {
                    if (keyInput) {
                        keyInput.value = '';
                        keyInput.placeholder = 'Kayıtlı API Key mevcut (güncellemek için girin)';
                    }
                    if (msgEl) {
                        msgEl.textContent = '✓ Gemini API Key kaydedildi!';
                        msgEl.classList.remove('hidden');
                        setTimeout(() => msgEl.classList.add('hidden'), 3000);
                    }
                }
            } catch {}
        });
    }

    const kvkkFooterLink = document.getElementById('kvkk-footer-link');
    if (kvkkFooterLink) {
        kvkkFooterLink.addEventListener('click', async (e) => {
            e.preventDefault();
            await openSettingsModal();
            document.querySelectorAll('.settings-tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.settings-tab-content').forEach(c => c.classList.remove('active'));
            const privTab = document.querySelector('.settings-tab[data-tab="privacy"]');
            const privContent = document.getElementById('tab-privacy');
            if (privTab) privTab.classList.add('active');
            if (privContent) privContent.classList.add('active');
            const kvkkSec = document.getElementById('kvkk-section');
            if (kvkkSec) kvkkSec.scrollIntoView({ behavior: 'smooth' });
        });
    }

    loadSubscriptionUI();

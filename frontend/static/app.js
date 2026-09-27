// ============================================================
// mini-openclaw — frontend logic
// ============================================================
//
// This file is intentionally split from index.html so it's easy
// to find and extend. It does three jobs:
//   1. Check /status on load and show a live connection indicator
//   2. Send messages to /chat and render the conversation
//   3. Handle the reset button
//
// If you want to add a feature (streaming replies, markdown
// rendering, a model picker, etc.) this is the file to edit.
// ============================================================

const chatWindow = document.getElementById("chat-window");
const emptyState = document.getElementById("empty-state");
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const resetBtn = document.getElementById("reset-btn");
const researchToggle = document.getElementById("research-toggle");
const statusDot = document.getElementById("status-dot");
const statusText = document.getElementById("status-text");
const imagePanel = document.getElementById("image-panel");
const imagePanelCollapseBtn = document.getElementById("image-panel-collapse-btn");
const optionsBtn = document.getElementById("options-btn");
const optionsMenu = document.getElementById("options-menu");

// Voice elements. These exist in the HTML but stay hidden until
// /voice/status confirms Kokoro is actually installed and loaded.
const voiceToggleWrap = document.getElementById("voice-toggle-wrap");
const voiceToggle = document.getElementById("voice-toggle");
const voicePicker = document.getElementById("voice-picker");

// Model switcher elements.
const modelPicker = document.getElementById("model-picker");
const providerForm = document.getElementById("provider-form");
const providerNamePicker = document.getElementById("provider-name-picker");
const providerKeyInput = document.getElementById("provider-key-input");
const providerConnectBtn = document.getElementById("provider-connect-btn");

// --- Connection status -------------------------------------------------

async function checkStatus() {
  try {
    const res = await fetch("/status");
    const data = await res.json();

    if (!data.connected) {
      setStatus("offline", "ollama not reachable");
      return;
    }

    if (!data.model_available) {
      setStatus("offline", `model "${data.model}" not pulled`);
      return;
    }

    setStatus("online", data.model);
  } catch (err) {
    setStatus("offline", "could not reach server");
  }
}

function setStatus(state, label) {
  statusDot.className = "dot dot--" + state; // dot--online | dot--offline | dot--pending
  statusText.textContent = label;
}

// --- Voice (Kokoro TTS) ------------------------------------------------
//
// Self-contained on purpose. If the server says voice is unavailable,
// voiceAvailable stays false and every function below quietly does
// nothing — the rest of the chat behaves exactly as it did before.

let voiceAvailable = false;
let currentAudio = null; // only one thing speaks at a time

async function checkVoice() {
  try {
    const res = await fetch("/voice/status");
    const data = await res.json();

    if (!data.available) {
      console.log("[voice] off:", data.reason);
      return; // controls stay hidden
    }

    voiceAvailable = true;

    // fill the voice picker
    (data.voices || []).forEach((name) => {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = name;
      voicePicker.appendChild(option);
    });

    // remember what the user picked last time
    const savedVoice = localStorage.getItem("voice_name");
    voicePicker.value = savedVoice || data.default_voice || "af_heart";
    voiceToggle.checked = localStorage.getItem("voice_on") === "yes";

    voiceToggleWrap.hidden = false;
    voicePicker.hidden = false;
  } catch (err) {
    console.log("[voice] status check failed:", err.message);
  }
}

function stopSpeaking() {
  if (currentAudio) {
    currentAudio.pause();
    currentAudio = null;
  }
  document.querySelectorAll(".speak-btn").forEach((btn) => {
    btn.classList.remove("speak-btn--playing", "speak-btn--loading");
    btn.textContent = "🔊";
  });
}

async function speak(text, btn) {
  if (!voiceAvailable || !text) return;

  stopSpeaking(); // never let two replies talk over each other

  if (btn) {
    btn.classList.add("speak-btn--loading");
    btn.textContent = "…";
  }

  try {
    const res = await fetch("/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text, voice: voicePicker.value }),
    });

    if (!res.ok) {
      // the server sends JSON on failure, not audio
      const problem = await res.json().catch(() => ({ error: "voice failed" }));
      console.log("[voice] " + problem.error);
      stopSpeaking();
      return;
    }

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);

    currentAudio = new Audio(url);

    if (btn) {
      btn.classList.remove("speak-btn--loading");
      btn.classList.add("speak-btn--playing");
      btn.textContent = "⏹";
    }

    currentAudio.onended = () => {
      URL.revokeObjectURL(url); // let the browser free the memory
      stopSpeaking();
      // mic.js waits for this before listening again, so the microphone
      // never picks up the assistant's own voice.
      document.dispatchEvent(new CustomEvent("assistant-done-speaking"));
    };

    await currentAudio.play();
  } catch (err) {
    console.log("[voice] could not play:", err.message);
    stopSpeaking();
  }
}

function addSpeakButton(row, text) {
  if (!voiceAvailable) return;

  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "speak-btn";
  btn.title = "Read this out loud";
  btn.textContent = "🔊";

  btn.addEventListener("click", () => {
    // clicking a playing button stops it instead of restarting
    if (btn.classList.contains("speak-btn--playing")) {
      stopSpeaking();
    } else {
      speak(text, btn);
    }
  });

  row.appendChild(btn);
}

// --- Model switcher ------------------------------------------------------
//
// model-picker lists every locally-pulled Ollama model plus a fixed
// "other provider…" option. Picking that reveals provider-form (a
// provider select + password-type API key input) instead of a model
// name — the key is sent once to POST /provider and held server-side in
// memory only; it is never written to localStorage or logged here.
//
// Cloud options carry their provider/model in data-* attributes rather
// than encoding them into the option's value — Ollama model names
// themselves routinely contain colons (e.g. "gemma4:31b-cloud"), so a
// "provider:model" string value would be ambiguous with a plain Ollama
// tag and impossible to tell apart reliably.

const OTHER_PROVIDER_VALUE = "__other__";

async function checkModels() {
  try {
    const res = await fetch("/models");
    const data = await res.json();

    (data.ollama_models || []).forEach((name) => {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = name;
      modelPicker.appendChild(option);
    });

    const otherOption = document.createElement("option");
    otherOption.value = OTHER_PROVIDER_VALUE;
    otherOption.textContent = "other provider…";
    modelPicker.appendChild(otherOption);

    if (data.active_provider === "ollama") {
      modelPicker.value = data.active_model;
    } else {
      const option = addCloudOption(data.active_provider, data.active_model);
      modelPicker.value = option.value;
    }
    modelPicker.hidden = false;
  } catch (err) {
    console.log("[model] list fetch failed:", err.message);
  }
}

function addCloudOption(provider, model) {
  const existing = Array.from(modelPicker.options).find(
    (opt) => opt.dataset.provider === provider && opt.dataset.model === model
  );
  if (existing) return existing;

  const option = document.createElement("option");
  option.value = `cloud:${modelPicker.options.length}`; // just needs to be unique; routing reads the data-* attributes below
  option.textContent = `${provider} · ${model}`;
  option.dataset.provider = provider;
  option.dataset.model = model;
  modelPicker.insertBefore(option, modelPicker.querySelector(`option[value="${OTHER_PROVIDER_VALUE}"]`));
  return option;
}

async function switchProvider(body) {
  try {
    const res = await fetch("/provider", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (data.status === "ok") {
      setStatus("online", body.provider === "ollama" ? data.model : `${data.provider} · ${data.model}`);
    } else {
      addMessage(data.error || "Could not switch model", "error");
    }
    return data;
  } catch (err) {
    console.log("[model] switch failed:", err.message);
    return null;
  }
}

modelPicker.addEventListener("change", () => {
  if (modelPicker.value === OTHER_PROVIDER_VALUE) {
    providerForm.hidden = false;
    return;
  }
  providerForm.hidden = true;

  const selected = modelPicker.selectedOptions[0];
  if (selected.dataset.provider) {
    switchProvider({ provider: selected.dataset.provider });
  } else {
    localStorage.setItem("model_name", modelPicker.value);
    switchProvider({ provider: "ollama", model: modelPicker.value });
  }
});

providerConnectBtn.addEventListener("click", async () => {
  const provider = providerNamePicker.value;
  const apiKey = providerKeyInput.value.trim();
  if (!apiKey) return;

  const data = await switchProvider({ provider, api_key: apiKey });
  providerKeyInput.value = ""; // never leave the key sitting in the field

  if (data && data.status === "ok") {
    const option = addCloudOption(data.provider, data.model);
    modelPicker.value = option.value;
    providerForm.hidden = true;
  }
});

// --- Rendering messages --------------------------------------------------

function hideEmptyState() {
  if (emptyState) emptyState.remove();
}

// --- Collapsible image panel ------------------------------------------
//
// Starts collapsed (see the "collapsed" class in index.html) so it
// doesn't take up space when there's nothing to show. It opens itself
// the moment a real image lands in it, and you can always open or
// close it by hand by clicking it.

function expandImagePanel() {
  imagePanel.classList.remove("collapsed");
}

function collapseImagePanel() {
  imagePanel.classList.add("collapsed");
}

imagePanel.addEventListener("click", () => {
  if (imagePanel.classList.contains("collapsed")) expandImagePanel();
});

imagePanelCollapseBtn.addEventListener("click", (e) => {
  e.stopPropagation(); // otherwise the click also bubbles up and reopens it
  collapseImagePanel();
});

// --- Options menu (research mode, voice, hands-free, reset) -----------
//
// Everything that used to be a row of controls in the status bar now
// lives behind the ">" button, so it doesn't crowd the page. The
// controls themselves (research-toggle, voice-toggle, etc.) are
// untouched — this just opens and closes the box they sit in.

function closeOptionsMenu() {
  optionsMenu.classList.remove("open");
  optionsBtn.setAttribute("aria-expanded", "false");
}

optionsBtn.addEventListener("click", (e) => {
  e.stopPropagation(); // otherwise the document click listener below closes it immediately
  const isOpen = optionsMenu.classList.toggle("open");
  optionsBtn.setAttribute("aria-expanded", String(isOpen));
});

// Close on a click anywhere else, but not on a click inside the menu
// itself (picking a voice or flipping a toggle shouldn't close it).
document.addEventListener("click", (e) => {
  if (!optionsMenu.contains(e.target)) closeOptionsMenu();
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeOptionsMenu();
});

function extractImages(text) {
  const imageRegex = /!\[([^\]]*)\]\(([^)]+)\)/g;
  const images = [];
  const cleanedText = text.replace(imageRegex, (match, alt, url) => {
    images.push({ alt, url });
    return "";
  }).trim();
  return { cleanedText, images };
}

function addImageToPanel(alt, url) {
  const panelBody = document.getElementById("image-panel-body");
  const empty = panelBody.querySelector(".image-panel__empty");
  if (empty) empty.remove();

  const item = document.createElement("div");
  item.className = "image-panel__item";

  const img = document.createElement("img");
  img.src = url;
  img.alt = alt;
  item.appendChild(img);

  if (alt) {
    const caption = document.createElement("p");
    caption.className = "image-panel__caption";
    caption.textContent = alt;
    item.appendChild(caption);
  }

  panelBody.appendChild(item);
  panelBody.scrollTop = panelBody.scrollHeight;
  expandImagePanel(); // a new image is exactly when it should open on its own
}

function resetImagePanel() {
  const panelBody = document.getElementById("image-panel-body");
  panelBody.innerHTML = '<p class="image-panel__empty">No images yet.</p>';
  collapseImagePanel(); // nothing to show yet, so fold it back up
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function formatMarkdown(text) {
  let formatted = escapeHtml(text);

  formatted = formatted.replace(/^#{1,6} (.*)$/gm, "<h4>$1</h4>");

  formatted = formatted.replace(
    /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
    '<a href="$2" target="_blank" rel="noopener">$1</a>'
  );

  formatted = formatted.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");

  formatted = formatted.replace(/^[*-] (.*)$/gm, "<li>$1</li>");
  formatted = formatted.replace(/(<li>[\s\S]*?<\/li>)/g, "<ul>$1</ul>");
  formatted = formatted.replace(/<\/ul>\s*<ul>/g, "");

  // Single-asterisk italics (e.g. *Mirzapur*). Runs after the bullet-list
  // regex above so a "* " list marker is already <li>-wrapped and can't be
  // mistaken for the opening asterisk of an italic span.
  formatted = formatted.replace(/\*([^\s*][^*]*?)\*/g, "<em>$1</em>");

  // Strip newlines that sit right next to list tags so blank lines
  // between/around list items don't turn into extra visual gaps once
  // we convert the remaining newlines to <br> below.
  formatted = formatted.replace(/\n+(?=<\/?(li|ul)>)/g, "");
  formatted = formatted.replace(/(<\/li>|<\/ul>)\n+/g, "$1");

  formatted = formatted.replace(/\n/g, "<br>");
  return formatted;
}

function addMessage(text, role) {
  // role is "user" | "assistant" | "error"
  hideEmptyState();

  let displayText = text;

  if (role === "assistant") {
    const { cleanedText, images } = extractImages(text);
    images.forEach((image) => addImageToPanel(image.alt, image.url));
    if (images.length > 0) {
      displayText = cleanedText || "Here you go — check the image panel on the left.";
    }
  }

  const row = document.createElement("div");
  row.className = "row row--" + role;

  const label = document.createElement("div");
  label.className = "row__label";
  label.textContent = role === "user" ? "you" : role === "error" ? "error" : "assistant";

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  if (role === "assistant") {
    bubble.innerHTML = formatMarkdown(displayText);
  } else {
    bubble.textContent = displayText;
  }

  row.appendChild(label);
  row.appendChild(bubble);

  // A replay button on every assistant reply, so you can hear any answer
  // again later even with auto-speak switched off.
  if (role === "assistant") {
    addSpeakButton(row, displayText);
  }

  chatWindow.appendChild(row);
  chatWindow.scrollTop = chatWindow.scrollHeight;

  return row;
}

function addThinkingIndicator(researching) {
  hideEmptyState();

  const row = document.createElement("div");
  row.className = "row row--assistant";
  row.id = "thinking-row";

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  const label = researching
    ? '<span class="mono">researching, this can take a minute…</span> '
    : "";
  bubble.innerHTML =
    label + '<span class="thinking-dots"><span></span><span></span><span></span></span>';

  row.appendChild(bubble);
  chatWindow.appendChild(row);
  chatWindow.scrollTop = chatWindow.scrollHeight;
}

function removeThinkingIndicator() {
  const row = document.getElementById("thinking-row");
  if (row) row.remove();
}

// --- Sending messages ------------------------------------------------

async function sendMessage(message) {
  addMessage(message, "user");
  resetImagePanel();

  const researching = researchToggle && researchToggle.checked;
  addThinkingIndicator(researching);

  input.disabled = true;

  try {
    const endpoint = researching ? "/research" : "/chat";
    const body = researching ? { topic: message } : { message };

    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();

    removeThinkingIndicator();

    if (data.error) {
      addMessage(data.error, "error");
    } else {
      const row = addMessage(data.reply, "assistant");

      // Auto-speak only when the toggle is on. Wrapped so a voice
      // failure can never stop the reply from being shown.
      if (voiceAvailable && voiceToggle.checked) {
        const btn = row.querySelector(".speak-btn");
        speak(data.reply, btn);
      } else {
        // Nothing is going to be spoken, so hands-free mode can listen
        // again straight away.
        document.dispatchEvent(new CustomEvent("assistant-done-speaking"));
      }
    }
  } catch (err) {
    removeThinkingIndicator();
    addMessage("Could not reach the server: " + err.message, "error");
  } finally {
    input.disabled = false;
    input.focus();
  }
}

// --- Event wiring ------------------------------------------------------

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const message = input.value.trim();
  if (!message) return;
  input.value = "";
  sendMessage(message);
});

// Remember the voice settings between page reloads.
if (voiceToggle) {
  voiceToggle.addEventListener("change", () => {
    localStorage.setItem("voice_on", voiceToggle.checked ? "yes" : "no");
    if (!voiceToggle.checked) stopSpeaking();
  });
}

if (voicePicker) {
  voicePicker.addEventListener("change", () => {
    localStorage.setItem("voice_name", voicePicker.value);
    stopSpeaking(); // old audio was the previous voice
  });
}

resetBtn.addEventListener("click", async () => {
  resetBtn.disabled = true;
  stopSpeaking();
  await fetch("/reset", { method: "POST" });
  chatWindow.innerHTML = "";
  chatWindow.appendChild(emptyState || makeEmptyState());
  resetImagePanel();
  resetBtn.disabled = false;
  closeOptionsMenu();
});

function makeEmptyState() {
  const div = document.createElement("div");
  div.id = "empty-state";
  div.className = "empty-state";
  div.innerHTML =
    '<p class="empty-state__lead">No messages yet.</p>' +
    '<p class="empty-state__sub">Everything below runs on your own machine through Ollama. Ask something to get started.</p>';
  return div;
}

// --- Init ------------------------------------------------------------

// These run one after the other, NOT at the same time. The server uses
// threaded=False (Playwright needs that), so it handles one connection
// at a time — firing both fetches together makes the second one fail
// with ERR_CONNECTION_RESET.
checkStatus().then(checkVoice).then(checkModels);

input.focus();
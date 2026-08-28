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

// --- Rendering messages --------------------------------------------------

function hideEmptyState() {
  if (emptyState) emptyState.remove();
}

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
}

function resetImagePanel() {
  const panelBody = document.getElementById("image-panel-body");
  panelBody.innerHTML = '<p class="image-panel__empty">No images yet.</p>';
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
      addMessage(data.reply, "assistant");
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

resetBtn.addEventListener("click", async () => {
  resetBtn.disabled = true;
  await fetch("/reset", { method: "POST" });
  chatWindow.innerHTML = "";
  chatWindow.appendChild(emptyState || makeEmptyState());
  resetImagePanel();
  resetBtn.disabled = false;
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

checkStatus();
input.focus();
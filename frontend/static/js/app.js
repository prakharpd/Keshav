// Keshav chat page: the last script. It connects the pieces and starts them.
//
// The other files in this folder each do one job (see index.html for the
// order they load in). They share plain global names, and mic.js (next to
// this folder) uses input, form, sendMessage, speak and addMessage.

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const message = input.value.trim();
  if (!message) return;
  input.value = "";
  sendMessage(message);
});

stopBtn.addEventListener("click", () => fetch("/chat/stop", { method: "POST" }));

resetBtn.addEventListener("click", async () => {
  resetBtn.disabled = true;
  stopSpeaking();
  await fetch("/reset", { method: "POST" });
  chatWindow.innerHTML = "";
  chatWindow.appendChild(emptyState || makeEmptyState());
  resetImagePanel();
  resetBrowserPanel();
  resetBtn.disabled = false;
  closeOptionsMenu();
});

rememberVoiceChoices();
Promise.all([checkStatus(), checkVoice(), checkModels(), refreshBrowserState()]);
input.focus();

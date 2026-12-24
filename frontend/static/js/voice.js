// Voice (Kokoro text to speech).
// If the server says voice is not available, voiceAvailable stays false and
// everything here quietly does nothing.

let voiceAvailable = false;
let currentAudio = null; // only one thing speaks at a time

async function checkVoice() {
  try {
    const res = await fetch("/voice/status");
    const data = await res.json();
    if (!data.available) {
      console.log("[voice] off:", data.reason);
      return;
    }
    voiceAvailable = true;
    (data.voices || []).forEach((name) => {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = name;
      voicePicker.appendChild(option);
    });
    voicePicker.value = localStorage.getItem("voice_name") || data.default_voice || "af_heart";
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

function showSpeakState(btn, state, label) {
  if (!btn) return;
  btn.classList.remove("speak-btn--loading", "speak-btn--playing");
  btn.classList.add(state);
  btn.textContent = label;
}

async function speak(text, btn) {
  if (!voiceAvailable || !text) return;
  stopSpeaking(); // never let two replies talk over each other
  showSpeakState(btn, "speak-btn--loading", "…");
  try {
    const res = await fetch("/speak", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: text, voice: voicePicker.value }),
    });
    if (!res.ok) {
      const problem = await res.json().catch(() => ({ error: "voice failed" }));
      console.log("[voice] " + problem.error);
      stopSpeaking();
      return;
    }
    const url = URL.createObjectURL(await res.blob());
    currentAudio = new Audio(url);
    showSpeakState(btn, "speak-btn--playing", "⏹");
    currentAudio.onended = () => {
      URL.revokeObjectURL(url);
      stopSpeaking();
      // mic.js waits for this, so the microphone never hears the assistant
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
    if (btn.classList.contains("speak-btn--playing")) stopSpeaking();
    else speak(text, btn);
  });
  row.appendChild(btn);
}

function rememberVoiceChoices() {
  voiceToggle.addEventListener("change", () => {
    localStorage.setItem("voice_on", voiceToggle.checked ? "yes" : "no");
    if (!voiceToggle.checked) stopSpeaking();
  });
  voicePicker.addEventListener("change", () => {
    localStorage.setItem("voice_name", voicePicker.value);
    stopSpeaking(); // the old audio was the previous voice
  });
}

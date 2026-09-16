// ============================================================
// mini-openclaw — speech to text (the "ears")
// ============================================================
//
// Separate file on purpose. Delete it and remove the <script> tag in
// index.html and the app goes back to typing only — nothing else
// depends on it.
//
// This uses the browser's built-in SpeechRecognition. That means:
//   - nothing to install, no model download, no extra RAM
//   - works in Chrome and Edge (Firefox has no recognition support)
//   - needs http://localhost or https, which is what you already use
//
// It shares globals with app.js (input, form, sendMessage, speak,
// voiceAvailable). This file must load AFTER app.js.
// ============================================================

const micBtn = document.getElementById("mic-btn");
const handsFreeWrap = document.getElementById("hands-free-wrap");
const handsFreeToggle = document.getElementById("hands-free-toggle");
const micLang = document.getElementById("mic-lang");

// Browsers disagree on the name, so check both.
const SpeechRecognitionAPI =
  window.SpeechRecognition || window.webkitSpeechRecognition;

let recognition = null;
let listening = false;
let stoppedOnPurpose = false; // tells us not to auto-restart
let silenceTimer = null;
const HANDS_FREE_PAUSE_MS = 1500; // hands-free: how long true silence must last before we consider the turn done

// --- setup ------------------------------------------------------------

function setupMic() {
  // Show the button no matter what. Hiding it on failure just looks
  // broken - if speech isn't available the button says so when clicked.
  micBtn.hidden = false;

  if (!SpeechRecognitionAPI) {
    micBtn.classList.add("mic-btn--off");
    micBtn.title = "Speech input not available in this browser - click for details";
    console.log("[mic] no SpeechRecognition in this browser");
    console.log("[mic] secure context:", window.isSecureContext, "| origin:", location.origin);
    return; // hands-free and language pickers stay hidden - nothing to control
  }

  recognition = new SpeechRecognitionAPI();
  recognition.continuous = false;     // stop after one sentence
  recognition.interimResults = true;  // show words as they are said
  recognition.maxAlternatives = 1;
  recognition.lang = localStorage.getItem("mic_lang") || "en-IN";

  micLang.value = recognition.lang;
  handsFreeToggle.checked = localStorage.getItem("hands_free") === "yes";

  handsFreeWrap.hidden = false;
  micLang.hidden = false;

  wireRecognition();

  // .checked was just restored from storage, but setting it via JS never
  // fires a "change" event — the only place that starts hands-free
  // listening. Without this, a hands-free session left ON from a
  // previous visit shows as checked but never actually listens.
  if (handsFreeToggle.checked) {
    startListening();
  }
}

function wireRecognition() {
  recognition.onstart = () => {
    listening = true;
    micBtn.classList.add("mic-btn--listening");
    micBtn.textContent = "⏺";
    micBtn.title = "Listening — click to stop";
    input.placeholder = "Listening…";
  };

  recognition.onresult = (event) => {
    if (stoppedOnPurpose) return; // trailing result after our own .stop() - ignore it

    if (recognition.continuous) {
      // Hands-free: results build up across the whole session, so
      // recompute the full transcript from scratch every time instead
      // of just the newest chunk.
      const finalParts = [];
      const interimParts = [];

      for (let i = 0; i < event.results.length; i++) {
        const chunk = event.results[i][0].transcript.trim();
        if (!chunk) continue;
        if (event.results[i].isFinal) {
          finalParts.push(chunk);
        } else {
          interimParts.push(chunk);
        }
      }

      const finalText = finalParts.join(" ");
      const interimText = interimParts.join(" ");
      input.value = [finalText, interimText].filter(Boolean).join(" ");

      if (!input.value) return; // nothing usable yet - don't arm the timer

      // Don't send the moment Chrome finalizes a phrase - that's just
      // Chrome's own aggressive pause detection, and cuts people off
      // mid-thought. Instead, wait for real silence (no new speech at
      // all for HANDS_FREE_PAUSE_MS) before deciding the turn is done.
      // A fresh transcript chunk is an early, legitimate "still going"
      // signal when the cloud STT is keeping up - onspeechend below
      // covers the case where it falls behind.
      armSilenceTimer();
    } else {
      // Manual single-shot mic button: unchanged - send as soon as
      // Chrome finalizes the one thing you said.
      let finalText = "";
      let interimText = "";

      for (let i = event.resultIndex; i < event.results.length; i++) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          finalText += chunk;
        } else {
          interimText += chunk;
        }
      }

      input.value = (finalText || interimText).trim();

      if (finalText.trim()) {
        stoppedOnPurpose = true;
        recognition.stop();
        submitHeard(finalText.trim());
      }
    }
  };

  // Local mic voice-activity detection (VAD) - independent of the cloud
  // STT round-trip that drives onresult above. A slow STT response (not
  // an actual pause) can make onresult go quiet for a while even though
  // the user is still talking; these give a second, more direct "are
  // they still making sound right now" signal so hands-free doesn't cut
  // them off just because the transcript lagged.
  recognition.onspeechstart = () => {
    if (!recognition.continuous) return; // manual mode: untouched
    clearTimeout(silenceTimer);
  };

  recognition.onspeechend = () => {
    if (!recognition.continuous) return; // manual mode: untouched
    if (stoppedOnPurpose) return; // trailing event after our own .stop()
    if (!input.value.trim()) return; // nothing captured yet - nothing to submit
    armSilenceTimer();
  };

  recognition.onerror = (event) => {
    // "no-speech" just means silence, "aborted" means we stopped it
    // ourselves — neither is worth bothering the user about.
    if (event.error === "no-speech" || event.error === "aborted") {
      return;
    }

    console.log("[mic] error:", event.error);

    let message;
    if (event.error === "not-allowed") {
      message = "Microphone blocked. Allow mic access for this site in your browser, then try again.";
    } else if (event.error === "audio-capture") {
      message = "No microphone found. Check that one is connected and selected in your system/browser settings, then try again.";
    } else if (event.error === "network") {
      message = "Could not reach the online speech service. Chrome/Edge need internet access to turn speech into text — check your connection (or firewall/VPN), then try again.";
    } else if (event.error === "service-not-allowed") {
      message = "Speech recognition was blocked by your browser or an extension (e.g. Brave disables this by default under Settings > Privacy). Turn it on, then try again.";
    } else {
      message = `Speech input stopped unexpectedly (${event.error}). Try again, or type your message instead.`;
    }
    addMessage(message, "error");

    clearTimeout(silenceTimer);

    // Whatever just happened is a hard stop for this listening session —
    // turn hands-free off so it doesn't silently retry in a loop, and so
    // the toggle doesn't sit there showing "on" while nothing listens.
    handsFreeToggle.checked = false;
    localStorage.setItem("hands_free", "no");
  };

  recognition.onend = () => {
    clearTimeout(silenceTimer); // belt-and-suspenders against a stray browser-forced session end
    listening = false;
    micBtn.classList.remove("mic-btn--listening");
    micBtn.textContent = "🎤";
    micBtn.title = "Speak your message";
    input.placeholder = "Message your assistant…";

    // Hands-free: if it stopped because of silence (not because we sent
    // something or the user clicked stop), start listening again.
    if (handsFreeToggle.checked && !stoppedOnPurpose && !input.disabled) {
      startListening();
    }
    stoppedOnPurpose = false;
  };
}

// --- actions ----------------------------------------------------------

function startListening() {
  if (!recognition || listening) return;

  // Never listen while the assistant is talking, or the microphone
  // hears the assistant and answers itself in a loop.
  if (currentAudio && !currentAudio.paused) return;

  // Never listen while a reply is still being worked on.
  if (input.disabled) return;

  // Manual click = single utterance, sent as soon as it's heard.
  // Hands-free = keep listening through pauses; onresult decides when
  // you're actually done, using its own silence timer.
  recognition.continuous = handsFreeToggle.checked;
  stoppedOnPurpose = false;
  try {
    recognition.start();
  } catch (err) {
    // start() throws if it is already running — harmless
    console.log("[mic] could not start:", err.message);
  }
}

function stopListening() {
  if (!recognition || !listening) return;
  clearTimeout(silenceTimer);
  stoppedOnPurpose = true;
  recognition.stop();
}

function armSilenceTimer() {
  clearTimeout(silenceTimer);
  silenceTimer = setTimeout(fireHandsFreeSilence, HANDS_FREE_PAUSE_MS);
}

// Shared by both the onresult-armed path (a new transcript chunk arrived)
// and the onspeechend-armed path (local mic VAD says the user stopped
// making sound) - whichever timer reaches zero first ends the turn.
function fireHandsFreeSilence() {
  if (!listening || !input.value.trim()) return;
  stoppedOnPurpose = true;
  recognition.stop();
  submitHeard(input.value.trim());
}

function submitHeard(text) {
  if (!text) return;
  input.value = "";
  sendMessage(text);
}

// --- wiring -----------------------------------------------------------

if (micBtn) {
  micBtn.addEventListener("click", () => {
    if (!SpeechRecognitionAPI) {
      addMessage(
        "Speech input needs Chrome or Edge. Firefox has no speech recognition, " +
        "and Brave switches it off by default (Settings > Privacy > 'Web Speech API'). " +
        "Everything else, including the assistant reading replies out loud, still works.",
        "error"
      );
      return;
    }
    if (listening) {
      stopListening();
    } else {
      startListening();
    }
  });
}

if (handsFreeToggle) {
  handsFreeToggle.addEventListener("change", () => {
    localStorage.setItem("hands_free", handsFreeToggle.checked ? "yes" : "no");
    if (handsFreeToggle.checked) {
      startListening();
    } else {
      stopListening();
    }
  });
}

if (micLang) {
  micLang.addEventListener("change", () => {
    localStorage.setItem("mic_lang", micLang.value);
    if (recognition) {
      stopListening();
      recognition.lang = micLang.value;
    }
  });
}

// This is what makes it feel like a conversation: once the assistant
// has finished its turn, the microphone opens again by itself.
document.addEventListener("assistant-done-speaking", () => {
  if (handsFreeToggle && handsFreeToggle.checked) {
    // small pause so the last word of the reply does not get heard
    setTimeout(startListening, 400);
  }
});

// Stop listening the moment the user starts typing instead.
if (input) {
  input.addEventListener("keydown", () => {
    if (listening) stopListening();
  });
}

setupMic();

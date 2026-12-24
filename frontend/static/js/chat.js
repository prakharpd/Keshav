// Sending a message, and carrying on after an approval.

function finishAssistantReply(reply) {
  const row = addMessage(reply, "assistant");
  if (voiceAvailable && voiceToggle.checked) {
    speak(reply, row.querySelector(".speak-btn"));
  } else {
    document.dispatchEvent(new CustomEvent("assistant-done-speaking"));
  }
}

function postJson(url, body) {
  return fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

function showResult({ answer, pendingApproval, needsPerson }) {
  removeThinkingIndicator();
  if (pendingApproval || needsPerson) {
    if (pendingApproval) addApprovalCard(pendingApproval);
    else addHumanCard(needsPerson);
    document.dispatchEvent(new CustomEvent("assistant-done-speaking"));
  } else if (answer) {
    finishAssistantReply(answer);
  } else {
    addMessage("No reply from the agent.", "error");
  }
}

function showFailure(err) {
  removeThinkingIndicator();
  const detail = (err && err.message) || "network error";
  if (err && err.fromAgent) {
    addMessage(detail, "error");
  } else if (/network|fetch|load failed|aborted/i.test(detail)) {
    addMessage("The connection dropped while the agent was working. Wait a second and try again.", "error");
  } else {
    addMessage("Could not reach the server: " + detail, "error");
  }
}

async function runStream(request) {
  input.disabled = true;
  stopBtn.hidden = false;
  try {
    showResult(await consumeSse(await request()));
  } catch (err) {
    showFailure(err);
  } finally {
    stopBtn.hidden = true;
    input.disabled = false;
    input.focus();
  }
}

function sendMessage(message) {
  addMessage(message, "user");
  resetImagePanel();
  const researching = researchToggle && researchToggle.checked;
  addThinkingIndicator(researching);
  return runStream(() => postJson("/chat/stream", { message, mode: researching ? "research" : "" }));
}

function resumePending(approved) {
  addThinkingIndicator(false);
  setTraceStatus(approved ? "Continuing…" : "Skipping…");
  return runStream(() => postJson("/chat/resume", { approved }));
}

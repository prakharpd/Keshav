// The "thinking" bubble: what the agent is doing, and the answer while it
// is being written.

function addThinkingIndicator(researching) {
  hideEmptyState();
  const status = document.createElement("div");
  status.className = "trace-status mono";
  status.id = "trace-status";
  status.textContent = researching ? "researching, this can take a few minutes…" : "Thinking…";

  const log = document.createElement("div");
  log.className = "trace-log mono";
  log.id = "trace-log";

  const live = document.createElement("div");
  live.className = "live-answer";
  live.id = "live-answer";

  const dots = document.createElement("span");
  dots.className = "thinking-dots";
  dots.innerHTML = "<span></span><span></span><span></span>";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.append(status, log, live, dots);

  const row = makeRow("assistant");
  row.id = "thinking-row";
  row.appendChild(bubble);
  chatWindow.appendChild(row);
  scrollChatToEnd();
}

function removeThinkingIndicator() {
  const row = document.getElementById("thinking-row");
  if (row) row.remove();
}

function setTraceStatus(text) {
  const status = document.getElementById("trace-status");
  if (status) status.textContent = text;
}

function appendTrace(text) {
  const log = document.getElementById("trace-log");
  if (!log) return;
  const line = document.createElement("div");
  line.className = "trace-log__line";
  line.textContent = text;
  log.appendChild(line);
  log.scrollTop = log.scrollHeight;
  scrollChatToEnd();
}

function appendLiveText(piece) {
  const live = document.getElementById("live-answer");
  if (!live) return;
  setTraceStatus("Writing…");
  live.textContent += piece;
  scrollChatToEnd();
}

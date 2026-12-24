// The "thinking" bubble that shows what the agent is doing, and the
// approval card for risky tools.

function addThinkingIndicator(researching) {
  hideEmptyState();
  const status = document.createElement("div");
  status.className = "trace-status mono";
  status.id = "trace-status";
  status.textContent = researching ? "researching, this can take a few minutes…" : "Thinking…";

  const log = document.createElement("div");
  log.className = "trace-log mono";
  log.id = "trace-log";

  const dots = document.createElement("span");
  dots.className = "thinking-dots";
  dots.innerHTML = "<span></span><span></span><span></span>";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.append(status, log, dots);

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
  scrollChatToEnd();
}

function makeButton(className, text, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = text;
  button.addEventListener("click", onClick);
  return button;
}

function addApprovalCard(event) {
  hideEmptyState();
  const reason = document.createElement("p");
  reason.textContent = event.reason || "This action needs your OK.";
  const what = document.createElement("p");
  what.className = "mono trace-log__line";
  what.textContent = `${event.name || "tool"} ${JSON.stringify(event.args || {})}`;

  const answerWith = (approved) => {
    yes.disabled = no.disabled = true;
    resumePending(approved);
  };
  const yes = makeButton("btn-primary", "Approve", () => answerWith(true));
  const no = makeButton("options-menu__reset mono", "Deny", () => answerWith(false));
  const actions = document.createElement("div");
  actions.className = "approval-actions";
  actions.append(yes, no);

  const bubble = document.createElement("div");
  bubble.className = "bubble bubble--approval";
  bubble.append(reason, what, actions);
  const row = makeRow("assistant");
  row.appendChild(bubble);
  chatWindow.appendChild(row);
  scrollChatToEnd();
}

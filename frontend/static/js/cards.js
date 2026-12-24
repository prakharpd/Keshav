// Cards that wait for the person: "may I do this?" and "please do the
// human check, then continue".

function makeButton(className, text, onClick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = text;
  button.addEventListener("click", onClick);
  return button;
}

function addCard(parts, yesText, noText) {
  hideEmptyState();
  const answerWith = (approved) => {
    yes.disabled = no.disabled = true;
    resumePending(approved);
  };
  const yes = makeButton("btn-primary", yesText, () => answerWith(true));
  const no = makeButton("options-menu__reset mono", noText, () => answerWith(false));
  const actions = document.createElement("div");
  actions.className = "approval-actions";
  actions.append(yes, no);

  const bubble = document.createElement("div");
  bubble.className = "bubble bubble--approval";
  bubble.append(...parts, actions);
  const row = makeRow("assistant");
  row.appendChild(bubble);
  chatWindow.appendChild(row);
  scrollChatToEnd();
}

function paragraph(text, className) {
  const p = document.createElement("p");
  p.textContent = text;
  if (className) p.className = className;
  return p;
}

function addApprovalCard(event) {
  const what = `${event.name || "tool"} ${JSON.stringify(event.args || {}, null, 1)}`;
  addCard(
    [paragraph(event.reason || "This action needs your OK."), paragraph(what, "mono trace-log__line")],
    "Approve",
    "Deny"
  );
}

function addHumanCard(event) {
  addCard([paragraph(event.text), paragraph(event.url, "mono trace-log__line")], "Continue", "Skip");
}

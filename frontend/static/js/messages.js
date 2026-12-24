// Putting messages in the chat window.

function hideEmptyState() {
  if (emptyState) emptyState.remove();
}

function scrollChatToEnd() {
  chatWindow.scrollTop = chatWindow.scrollHeight;
}

function makeRow(role) {
  const row = document.createElement("div");
  row.className = "row row--" + role;
  return row;
}

// role is "user" | "assistant" | "error". Returns the row.
function addMessage(text, role) {
  hideEmptyState();
  let shownText = text;
  if (role === "assistant") {
    const { cleanedText, images } = extractImages(text);
    images.forEach((image) => addImageToPanel(image.alt, image.url));
    if (images.length > 0) shownText = cleanedText || "Here you go — check the image panel on the left.";
  }

  const label = document.createElement("div");
  label.className = "row__label";
  label.textContent = role === "user" ? "you" : role === "error" ? "error" : "assistant";

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  if (role === "assistant") bubble.innerHTML = formatMarkdown(shownText);
  else bubble.textContent = shownText;

  const row = makeRow(role);
  row.appendChild(label);
  row.appendChild(bubble);
  if (role === "assistant") addSpeakButton(row, shownText); // so any answer can be heard again
  chatWindow.appendChild(row);
  scrollChatToEnd();
  return row;
}

function makeEmptyState() {
  const div = document.createElement("div");
  div.id = "empty-state";
  div.className = "empty-state";
  div.innerHTML =
    '<p class="empty-state__lead">No messages yet.</p>' +
    '<p class="empty-state__sub">Local desktop agent — files, shell, web, and browser tools on your machine via Ollama. Ask something to get started.</p>';
  return div;
}

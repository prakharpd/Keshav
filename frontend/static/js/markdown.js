// A tiny markdown reader: headings, links, bold, italics and bullet lists.
// The text is made safe first, so nothing from the model can add real HTML.

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function formatMarkdown(text) {
  let html = escapeHtml(text);

  html = html.replace(/^#{1,6} (.*)$/gm, "<h4>$1</h4>");
  html = html.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
  html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");

  html = html.replace(/^[*-] (.*)$/gm, "<li>$1</li>");
  html = html.replace(/(<li>[\s\S]*?<\/li>)/g, "<ul>$1</ul>");
  html = html.replace(/<\/ul>\s*<ul>/g, "");

  // Single-asterisk italics. This runs after the list step, so a "* " list
  // marker is already a <li> and cannot be mistaken for the start of italics.
  html = html.replace(/\*([^\s*][^*]*?)\*/g, "<em>$1</em>");

  // Blank lines next to list tags would turn into extra gaps once the
  // remaining newlines become <br>, so remove them first.
  html = html.replace(/\n+(?=<\/?(li|ul)>)/g, "");
  html = html.replace(/(<\/li>|<\/ul>)\n+/g, "$1");
  return html.replace(/\n/g, "<br>");
}

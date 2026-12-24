// How an answer looks in the chat: tables, lists, code and links.

const test = require("node:test");
const assert = require("node:assert");
const { openPage } = require("./fake_page.js");

const page = openPage(["js/markdown.js"]);
const show = (text) => page.world.formatMarkdown(text);

test("headings, bold, lists and inline code", () => {
  assert.equal(show("## Commands\n- `/new` forget **this** chat\n- `/undo` take it back"),
    "<h4>Commands</h4><ul><li><code>/new</code> forget <strong>this</strong> chat</li><li><code>/undo</code> take it back</li></ul>");
});

test("tables", () => {
  const html = show("| a | b |\n|---|---|\n| 1 | 2 |");
  assert.match(html, /<th>a<\/th><th>b<\/th>/);
  assert.match(html, /<td>1<\/td><td>2<\/td>/);
  assert.doesNotMatch(html, /---/);
});

test("a code block stays exactly as it was written", () => {
  assert.equal(show("```\n**milk**\n- eggs\n```"), '<pre class="code">**milk**\n- eggs</pre>');
});

test("nothing from the model can add real HTML or a script link", () => {
  assert.doesNotMatch(show("<img src=x onerror=alert(1)>"), /<img/);
  assert.doesNotMatch(show("[click](javascript:alert(1))"), /<a /);
  assert.match(show("[ok](https://a.example/x)"), /<a href="https:\/\/a.example\/x" target="_blank"/);
});

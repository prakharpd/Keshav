// Talking to the assistant: the mic button and hands-free mode.

const test = require("node:test");
const assert = require("node:assert");
const { openPage } = require("./fake_page.js");

function open(options) {
  const page = openPage(["mic.js"], options);
  page.button = page.element("mic-btn");
  page.handsFree = page.element("hands-free-toggle");
  page.input = page.element("message-input");
  return page;
}

function handsFreePage() {
  const page = open();
  page.handsFree.checked = true;
  page.handsFree.fire("change");
  return page;
}

test("one click hears one sentence and sends it once", () => {
  const page = open();
  page.button.fire("click");
  page.mic.hear(["what is the", false]);
  assert.deepEqual([page.input.value, page.sent], ["what is the", []]);
  page.mic.hear(["what is the weather", true]);
  assert.deepEqual([page.sent, page.mic.on, page.input.value], [["what is the weather"], false, ""]);
});

test("a second click stops without sending", () => {
  const page = open();
  page.button.fire("click");
  page.button.fire("click");
  assert.deepEqual([page.mic.on, page.sent], [false, []]);
});

test("hands-free waits for real silence, not for a short pause", () => {
  const page = handsFreePage();
  page.mic.hear(["open wikipedia", true]);
  page.clock.pass(1000);
  assert.deepEqual(page.sent, []);
  page.mic.hear(["open wikipedia", true], ["and search for tea", true]);
  page.clock.pass(1000);
  assert.deepEqual(page.sent, []);
  page.clock.pass(600);
  assert.deepEqual(page.sent, ["open wikipedia and search for tea"]);
});

test("hands-free opens the microphone again after the reply", () => {
  const page = handsFreePage();
  page.mic.hear(["hello", true]);
  page.clock.pass(1600);
  assert.equal(page.mic.on, false);
  page.document.fire("assistant-done-speaking");
  page.clock.pass(400);
  assert.equal(page.mic.on, true);
});

test("it never listens while the assistant speaks or works", () => {
  const page = open();
  page.world.currentAudio = { paused: false };
  page.button.fire("click");
  assert.ok(!page.mic.on);
  page.world.currentAudio = null;
  page.input.disabled = true;
  page.button.fire("click");
  assert.ok(!page.mic.on);
});

test("typing stops the microphone", () => {
  const page = handsFreePage();
  page.input.fire("keydown");
  assert.equal(page.mic.on, false);
});

test("a blocked microphone is explained and hands-free goes off", () => {
  const page = handsFreePage();
  page.mic.onerror({ error: "not-allowed" });
  page.mic.stop();
  assert.match(page.errors[0], /Microphone blocked/);
  assert.deepEqual([page.handsFree.checked, page.mic.on], [false, false]);
});

test("a browser without speech says so when you click", () => {
  const page = open({ withMic: false });
  page.button.fire("click");
  assert.match(page.errors[0], /needs Chrome or Edge/);
});

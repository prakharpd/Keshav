// A pretend web page for the script tests: elements, a clock you move by hand,
// and a microphone that "hears" what the test says.

const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const STATIC = path.join(__dirname, "..", "..", "frontend", "static");

class Element extends EventTarget {
  constructor() {
    super();
    this.classList = { add() {}, remove() {} };
    this.value = this.textContent = this.placeholder = this.title = "";
    this.hidden = this.disabled = this.checked = false;
  }
  get innerHTML() {
    return this.textContent.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }
  fire(type) {
    this.dispatchEvent(new Event(type));
  }
}

function makeClock() {
  let now = 0;
  let timers = [];
  return {
    setTimeout: (run, wait) => { timers.push({ run, at: now + wait }); return timers.at(-1); },
    clearTimeout: (timer) => { timers = timers.filter((one) => one !== timer); },
    pass(ms) {
      now += ms;
      const due = timers.filter((one) => one.at <= now);
      timers = timers.filter((one) => one.at > now);
      due.forEach((one) => one.run());
    },
  };
}

class Microphone {
  start() { this.on = true; this.onstart(); }
  stop() { this.on = false; this.onend(); }
  // parts: [text, is it final?]
  hear(...parts) {
    const results = parts.map(([transcript, isFinal]) => Object.assign([{ transcript }], { isFinal }));
    this.onresult({ resultIndex: 0, results });
  }
}

function openPage(files, { withMic = true } = {}) {
  const elements = {};
  const saved = {};
  const page = { clock: makeClock(), sent: [], errors: [], mic: null };
  const document = new Element();
  document.getElementById = (id) => (elements[id] ??= new Element());
  document.createElement = () => new Element();
  page.element = document.getElementById;
  page.document = document;
  class Listener extends Microphone {
    constructor() { super(); page.mic = this; }
  }
  const world = vm.createContext({
    document, console: { log() {} }, location: { origin: "test" },
    window: withMic ? { SpeechRecognition: Listener } : {},
    localStorage: { getItem: (key) => saved[key] ?? null, setItem: (key, value) => { saved[key] = value; } },
    setTimeout: page.clock.setTimeout, clearTimeout: page.clock.clearTimeout,
    input: document.getElementById("message-input"), currentAudio: null,
    sendMessage: (text) => page.sent.push(text), addMessage: (text) => page.errors.push(text),
  });
  files.forEach((file) => vm.runInContext(fs.readFileSync(path.join(STATIC, file), "utf8"), world));
  page.world = world;
  page.run = (code) => vm.runInContext(code, world);
  return page;
}

module.exports = { openPage };

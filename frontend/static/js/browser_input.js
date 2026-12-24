// What you do in the live browser: click, scroll, type, paste.
//
// Each thing is sent to the server in order, one at a time, so two quick
// key presses can never swap places. While one is on its way, new scroll
// moves are added together into one, so fast scrolling stays smooth.

const inputQueue = [];
let inputBusy = false;

function sendBrowserInput(payload) {
  const last = inputQueue[inputQueue.length - 1];
  if (payload.action === "scroll" && last && last.action === "scroll") {
    last.deltaX += payload.deltaX;
    last.deltaY += payload.deltaY;
    last.x = payload.x;
    last.y = payload.y;
  } else {
    inputQueue.push(payload);
  }
  sendQueuedInput();
}

async function sendQueuedInput() {
  if (inputBusy) return;
  inputBusy = true;
  while (inputQueue.length) {
    try {
      await fetch("/browser/input", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(inputQueue.shift()),
      });
    } catch (err) {
      console.log("[browser] input failed:", err.message);
    }
  }
  inputBusy = false;
}

// Turns a place on the screen into a place on the page.
function pointOnPage(event) {
  const rect = browserPanelFrame.getBoundingClientRect();
  if (browserPanelFrame.hidden || rect.width < 2 || rect.height < 2) return null;
  const x = ((event.clientX - rect.left) / rect.width) * browserViewport.width;
  const y = ((event.clientY - rect.top) / rect.height) * browserViewport.height;
  const inside = x >= 0 && y >= 0 && x <= browserViewport.width && y <= browserViewport.height;
  return inside ? { x, y } : null;
}

browserPanelFrame.addEventListener("dragstart", (e) => e.preventDefault());

browserPanelFrame.addEventListener("pointerup", (e) => {
  if (e.button !== 0) return;
  e.preventDefault();
  browserPanelBody.focus();
  const point = pointOnPage(e);
  if (point) sendBrowserInput({ action: "click", x: point.x, y: point.y });
});

browserPanelFrame.addEventListener("contextmenu", (e) => {
  e.preventDefault();
  const point = pointOnPage(e);
  if (point) sendBrowserInput({ action: "click", x: point.x, y: point.y, button: "right" });
});

browserPanelBody.addEventListener("wheel", (e) => {
  if (browserPanelFrame.hidden) return;
  e.preventDefault();
  const point = pointOnPage(e) || {};
  sendBrowserInput({ action: "scroll", x: point.x, y: point.y, deltaX: e.deltaX, deltaY: e.deltaY });
}, { passive: false });

browserPanelBody.addEventListener("paste", (e) => {
  e.preventDefault();
  const text = e.clipboardData.getData("text");
  if (text) sendBrowserInput({ action: "paste", text });
});

// Shortcuts that belong to the browser itself.
function browserShortcut(e) {
  const withCtrl = e.ctrlKey || e.metaKey;
  const key = e.key.toLowerCase();
  if (withCtrl && key === "l") {
    browserPanelUrl.focus();
    browserPanelUrl.select();
  } else if ((withCtrl && key === "r") || e.key === "F5") {
    sendBrowserInput({ action: "reload" });
  } else if (e.altKey && e.key === "ArrowLeft") {
    sendBrowserInput({ action: "back" });
  } else if (e.altKey && e.key === "ArrowRight") {
    sendBrowserInput({ action: "forward" });
  } else {
    return false;
  }
  return true;
}

browserPanelBody.addEventListener("keydown", (e) => {
  if (e.target === browserPanelUrl) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "v") return; // the paste event handles it
  if (browserShortcut(e)) return e.preventDefault();
  if (["Shift", "Control", "Alt", "Meta", "CapsLock"].includes(e.key)) return;
  e.preventDefault();
  if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey) {
    sendBrowserInput({ action: "type", text: e.key });
  } else {
    const modifiers = { ctrl: e.ctrlKey, alt: e.altKey, shift: e.shiftKey, meta: e.metaKey };
    sendBrowserInput({ action: "key", key: e.key, modifiers });
  }
});

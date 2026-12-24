// The live browser panel.
//
// The picture is a video: the server pushes every change of the page as a
// motion-JPEG stream, and an <img> tag plays it. Nothing here asks for
// pictures one by one, which is why it stays smooth.

const IDLE_TEXT = "Idle — type a URL above, or ask the assistant. You can click, scroll, and type in the page.";

let browserViewport = { width: 1280, height: 800 };
let browserOpen = false; // do we show a page? (set when you type an address)
let browserSeen = false; // has the server confirmed that it has a page?
let streaming = false;
let stateTimer = null;

function startBrowserStream() {
  if (!browserOpen || streaming || browserPanel.classList.contains("collapsed")) return;
  streaming = true;
  browserPanelEmpty.hidden = true;
  browserPanelFrame.hidden = false;
  browserPanelFrame.src = "/browser/stream?t=" + Date.now(); // a fresh number so it never reuses an old stream
  stateTimer = setInterval(refreshBrowserState, 1000);
}

function stopBrowserStream() {
  streaming = false;
  clearInterval(stateTimer);
  browserPanelFrame.removeAttribute("src");
  browserPanelFrame.hidden = true;
  if (browserOpen) browserPanelEmpty.hidden = false;
}

function applyBrowserState(state) {
  if (!state || !state.ok) return;
  if (state.viewport) browserViewport = state.viewport;
  if (state.url && document.activeElement !== browserPanelUrl) browserPanelUrl.value = state.url;
  browserOpen = true;
  browserSeen = true;
}

async function refreshBrowserState() {
  try {
    const res = await fetch("/browser/state");
    const state = await res.json();
    if (state.ok) applyBrowserState(state);
    else if (browserSeen) resetBrowserPanel(); // the browser was closed on the server
  } catch (err) {
    /* the server is busy or restarting, try again next second */
  }
}

// The chat stream tells us when the agent opened or closed a page.
function showBrowserFrame(event) {
  if (event && event.closed) return resetBrowserPanel();
  applyBrowserState(event);
  expandBrowserPanel();
}

function resetBrowserPanel() {
  browserOpen = false;
  browserSeen = false;
  stopBrowserStream();
  browserPanelUrl.value = "";
  browserPanelEmpty.hidden = false;
  browserPanelEmpty.textContent = IDLE_TEXT;
  collapseBrowserPanel();
}


// If the video drops (the server restarted), start it again.
browserPanelFrame.addEventListener("error", () => {
  if (!streaming) return;
  streaming = false;
  clearInterval(stateTimer);
  setTimeout(startBrowserStream, 1500);
});

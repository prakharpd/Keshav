// The address bar, the back / forward / reload buttons, and keeping the page
// the same size as the panel.

let resizeTimer = null;
let lastSentSize = { width: 0, height: 0 };

// The page is drawn at the size of the panel, so what you see is what the page sees.
function sendPanelSize() {
  const width = Math.round(browserPanelBody.clientWidth);
  const height = Math.round(browserPanelBody.clientHeight);
  if (width < 120 || height < 120) return;
  if (width === lastSentSize.width && height === lastSentSize.height) return;
  lastSentSize = { width, height };
  browserViewport = { width, height };
  sendBrowserInput({ action: "resize", width, height });
}

// While you drag the panel edge we wait a moment, so the page is not resized on every pixel.
function syncBrowserViewport() {
  if (browserPanel.classList.contains("collapsed")) return;
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(sendPanelSize, 300);
}

async function goToAddress(text) {
  const wasCollapsed = browserPanel.classList.contains("collapsed");
  browserOpen = true; // the server starts the browser when it gets this
  expandBrowserPanel();
  if (wasCollapsed) await new Promise((done) => setTimeout(done, 250)); // let the panel finish opening
  sendPanelSize(); // size first, so the page loads at the right size
  sendBrowserInput({ action: "goto", url: text });
}

browserUrlForm.addEventListener("submit", (e) => {
  e.preventDefault();
  e.stopPropagation();
  const text = browserPanelUrl.value.trim();
  if (!text) return;
  browserPanelUrl.blur();
  goToAddress(text);
});

[[browserBack, "back"], [browserForward, "forward"], [browserReload, "reload"]].forEach(([button, action]) => {
  button.addEventListener("click", (e) => {
    e.stopPropagation();
    sendBrowserInput({ action });
  });
});

new ResizeObserver(syncBrowserViewport).observe(browserPanelBody);

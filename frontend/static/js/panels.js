// The two side panels (images on the left, browser on the right).
// Both start collapsed. Click a panel to open it, click its title or − to
// fold it up, and drag its inner edge to resize.

const PANEL_MIN = { image: 200, browser: 320 };
const COLLAPSED_WIDTH = 48;
const CHAT_MIN_WIDTH = 360;

function otherPanelWidth(which) {
  const other = which === "image" ? browserPanel : imagePanel;
  if (!other || other.classList.contains("collapsed")) return COLLAPSED_WIDTH;
  return other.getBoundingClientRect().width;
}

function clampPanelWidth(which, wanted) {
  const min = PANEL_MIN[which];
  const room = (appLayout.clientWidth || window.innerWidth) - otherPanelWidth(which) - CHAT_MIN_WIDTH - 32;
  return Math.round(Math.max(min, Math.min(Number(wanted) || min, Math.max(min, room))));
}

function setPanelWidth(which, width, remember) {
  const clamped = clampPanelWidth(which, width);
  appLayout.style.setProperty(`--${which}-panel-width`, clamped + "px");
  if (remember) localStorage.setItem(which + "_panel_width", String(clamped));
}

function restorePanelWidths() {
  ["image", "browser"].forEach((which) => {
    const saved = Number(localStorage.getItem(which + "_panel_width"));
    if (saved >= PANEL_MIN[which]) setPanelWidth(which, saved, false);
  });
}

function bindResize(handle, which, direction) {
  const panel = which === "image" ? imagePanel : browserPanel;
  handle.addEventListener("pointerdown", (e) => {
    if (panel.classList.contains("collapsed")) return;
    e.preventDefault();
    e.stopPropagation();
    const startX = e.clientX;
    const startWidth = panel.getBoundingClientRect().width;
    appLayout.classList.add("is-resizing");
    handle.setPointerCapture(e.pointerId);

    const onMove = (ev) => setPanelWidth(which, startWidth + direction * (ev.clientX - startX), false);
    const onUp = (ev) => {
      handle.releasePointerCapture(ev.pointerId);
      handle.removeEventListener("pointermove", onMove);
      handle.removeEventListener("pointerup", onUp);
      appLayout.classList.remove("is-resizing");
      setPanelWidth(which, panel.getBoundingClientRect().width, true);
      if (which === "browser") syncBrowserViewport();
    };
    handle.addEventListener("pointermove", onMove);
    handle.addEventListener("pointerup", onUp);
  });
}

function expandImagePanel() {
  imagePanel.classList.remove("collapsed");
  imagePanel.removeAttribute("title");
}

function collapseImagePanel() {
  imagePanel.classList.add("collapsed");
  imagePanel.title = "Click to expand";
}

function expandBrowserPanel() {
  browserPanel.classList.remove("collapsed");
  browserPanel.removeAttribute("title");
  startBrowserStream(); // the video only plays while the panel is open
  syncBrowserViewport();
}

function collapseBrowserPanel() {
  browserPanel.classList.add("collapsed");
  browserPanel.title = "Click to expand";
  stopBrowserStream();
}

function togglePanel(panel, expand, collapse) {
  if (panel.classList.contains("collapsed")) expand();
  else collapse();
}

function wirePanel(panel, header, closeBtn, expand, collapse, ignoreInHeader) {
  panel.addEventListener("click", (e) => {
    if (!panel.classList.contains("collapsed") || e.target.closest("input, textarea, form, button")) return;
    expand();
  });
  header.addEventListener("click", (e) => {
    if (e.target.closest(ignoreInHeader)) return;
    e.stopPropagation();
    togglePanel(panel, expand, collapse);
  });
  closeBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    collapse();
  });
}

wirePanel(imagePanel, imagePanelHeader, imagePanelCollapseBtn, expandImagePanel, collapseImagePanel, ".image-panel__collapse-btn");
wirePanel(
  browserPanel, browserPanelHeader, browserPanelCollapseBtn, expandBrowserPanel, collapseBrowserPanel,
  "input, form, .browser-panel__icon-btn, .browser-panel__collapse-btn"
);
bindResize(imageResize, "image", 1);
bindResize(browserResize, "browser", -1);
restorePanelWidths();

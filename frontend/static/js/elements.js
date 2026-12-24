// Every element the page scripts need, found once.
// These are plain globals: the other files (and mic.js) use them by name.

const chatWindow = document.getElementById("chat-window");
const emptyState = document.getElementById("empty-state");
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const resetBtn = document.getElementById("reset-btn");
const stopBtn = document.getElementById("stop-btn");
const researchToggle = document.getElementById("research-toggle");
const statusDot = document.getElementById("status-dot");
const statusText = document.getElementById("status-text");
const appLayout = document.querySelector(".app-layout");

const imagePanel = document.getElementById("image-panel");
const imagePanelHeader = document.getElementById("image-panel-header");
const imagePanelCollapseBtn = document.getElementById("image-panel-collapse-btn");
const imageResize = document.getElementById("image-resize");

const browserPanel = document.getElementById("browser-panel");
const browserPanelHeader = document.getElementById("browser-panel-header");
const browserPanelCollapseBtn = document.getElementById("browser-panel-collapse-btn");
const browserResize = document.getElementById("browser-resize");
const browserPanelFrame = document.getElementById("browser-panel-frame");
const browserPanelUrl = document.getElementById("browser-panel-url");
const browserPanelEmpty = document.getElementById("browser-panel-empty");
const browserPanelBody = document.getElementById("browser-panel-body");
const browserUrlForm = document.getElementById("browser-url-form");
const browserBack = document.getElementById("browser-back");
const browserForward = document.getElementById("browser-forward");
const browserReload = document.getElementById("browser-reload");

const optionsBtn = document.getElementById("options-btn");
const optionsMenu = document.getElementById("options-menu");

// Voice. These stay hidden until /voice/status says Kokoro is installed.
const voiceToggleWrap = document.getElementById("voice-toggle-wrap");
const voiceToggle = document.getElementById("voice-toggle");
const voicePicker = document.getElementById("voice-picker");

// Model switcher.
const modelPicker = document.getElementById("model-picker");
const providerForm = document.getElementById("provider-form");
const providerNamePicker = document.getElementById("provider-name-picker");
const providerKeyInput = document.getElementById("provider-key-input");
const providerModelInput = document.getElementById("provider-model-input");
const providerConnectBtn = document.getElementById("provider-connect-btn");

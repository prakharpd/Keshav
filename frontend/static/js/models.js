// The model picker in the options menu.
//
// It lists the models pulled into Ollama, plus "other provider…" which opens
// a small form (provider, model name, API key). The key is sent once to
// POST /provider and kept in server memory only. It is never saved here.
//
// Cloud options keep their provider and model in data-* attributes, because
// Ollama names already contain colons ("gemma4:31b-cloud").

const OTHER_PROVIDER_VALUE = "__other__";

function makeOption(value, label) {
  const option = document.createElement("option");
  option.value = value;
  option.textContent = label;
  return option;
}

async function checkModels() {
  try {
    const res = await fetch("/models");
    const data = await res.json();
    (data.ollama_models || []).forEach((name) => modelPicker.appendChild(makeOption(name, name)));
    modelPicker.appendChild(makeOption(OTHER_PROVIDER_VALUE, "other provider…"));
    if (data.active_provider === "ollama") {
      modelPicker.value = data.active_model;
    } else {
      modelPicker.value = addCloudOption(data.active_provider, data.active_model).value;
    }
    modelPicker.hidden = false;
  } catch (err) {
    console.log("[model] list fetch failed:", err.message);
  }
}

function addCloudOption(provider, model) {
  const existing = Array.from(modelPicker.options).find(
    (opt) => opt.dataset.provider === provider && opt.dataset.model === model
  );
  if (existing) return existing;
  const option = makeOption(`cloud:${modelPicker.options.length}`, `${provider} · ${model}`);
  option.dataset.provider = provider;
  option.dataset.model = model;
  modelPicker.insertBefore(option, modelPicker.querySelector(`option[value="${OTHER_PROVIDER_VALUE}"]`));
  return option;
}

async function switchProvider(body) {
  try {
    const res = await fetch("/provider", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    if (data.status === "ok") {
      setStatus("online", body.provider === "ollama" ? data.model : `${data.provider} · ${data.model}`);
    } else {
      addMessage(data.error || "Could not switch model", "error");
    }
    return data;
  } catch (err) {
    console.log("[model] switch failed:", err.message);
    return null;
  }
}

function onModelPicked() {
  if (modelPicker.value === OTHER_PROVIDER_VALUE) {
    providerForm.hidden = false;
    return;
  }
  providerForm.hidden = true;
  const picked = modelPicker.selectedOptions[0];
  if (picked.dataset.provider) {
    switchProvider({ provider: picked.dataset.provider, model: picked.dataset.model });
  } else {
    localStorage.setItem("model_name", modelPicker.value);
    switchProvider({ provider: "ollama", model: modelPicker.value });
  }
}

async function onConnectClicked() {
  const provider = providerNamePicker.value;
  const apiKey = providerKeyInput.value.trim();
  const model = providerModelInput ? providerModelInput.value.trim() : "";
  const keyless = providerNamePicker.selectedOptions[0].dataset.keyless === "1";
  if (!apiKey && !keyless) return;
  const body = { provider };
  if (apiKey) body.api_key = apiKey;
  if (model) body.model = model;
  const data = await switchProvider(body);
  providerKeyInput.value = ""; // never leave the key sitting in the field
  if (data && data.status === "ok") {
    modelPicker.value = addCloudOption(data.provider, data.model).value;
    providerForm.hidden = true;
  }
}

modelPicker.addEventListener("change", onModelPicked);
providerConnectBtn.addEventListener("click", onConnectClicked);

// The small light at the top right: is the model reachable?

function setStatus(state, label) {
  statusDot.className = "dot dot--" + state; // dot--online | dot--offline | dot--pending
  statusText.textContent = label;
}

async function checkStatus() {
  try {
    const res = await fetch("/status");
    const data = await res.json();
    if (!data.connected) {
      setStatus("offline", "ollama not reachable");
    } else if (!data.model_available) {
      setStatus("offline", `model "${data.model}" not pulled`);
    } else {
      setStatus("online", data.model);
    }
  } catch (err) {
    setStatus("offline", "could not reach server");
  }
}

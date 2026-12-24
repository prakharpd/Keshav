// Reads the agent's live events from the server (thoughts, tool calls,
// browser pictures, the answer) and shows each one as it arrives.

function showEvent(event, result) {
  if (event.type === "thought") {
    setTraceStatus("Thinking…");
    appendTrace("Thought: " + (event.text || ""));
  } else if (event.type === "tool_call") {
    setTraceStatus("Using: " + event.name);
    appendTrace(`Action: ${event.name} ${Object.values(event.args || {}).join(" · ").slice(0, 120)}`);
  } else if (event.type === "tool_result") {
    appendTrace("Result: " + String(event.result || "").slice(0, 240));
  } else if (event.type === "browser_frame") {
    showBrowserFrame(event);
  } else if (event.type === "token") {
    appendLiveText(event.text || "");
  } else if (event.type === "approval_needed") {
    result.pendingApproval = event;
  } else if (event.type === "needs_you") {
    result.needsPerson = event;
  } else if (event.type === "answer") {
    result.answer = event.text || "";
  } else if (event.type === "error") {
    const problem = new Error(event.text || "agent error");
    problem.fromAgent = true; // a real message from the agent, not a network problem
    throw problem;
  }
}

function parseEvent(part) {
  const line = part.trim();
  if (!line.startsWith("data:")) return null;
  try {
    return JSON.parse(line.slice(5).trim());
  } catch {
    return null;
  }
}

async function consumeSse(res) {
  if (!res.ok) {
    const data = await res.json().catch(() => ({ error: res.statusText }));
    throw new Error(data.error || "request failed");
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  const result = { answer: "", pendingApproval: null, needsPerson: null };
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop();
    for (const part of parts) {
      const event = parseEvent(part);
      if (event) showEvent(event, result);
    }
  }
  return result;
}

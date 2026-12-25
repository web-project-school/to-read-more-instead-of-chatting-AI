const BRIDGE_BASE_URL = "http://127.0.0.1:18765";

async function loadStatus() {
  const el = document.getElementById("status");
  const goalInput = document.getElementById("goal-input");
  try {
    const res = await fetch(`${BRIDGE_BASE_URL}/status`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const active = data.active_session
      ? `Active (p.${data.active_session.start_page}, ${data.active_session.elapsed_minutes} min)`
      : "Idle";
    el.innerHTML = [
      `<strong>Date:</strong> ${data.date}`,
      `<strong>Reading:</strong> ${data.verified_minutes} / ${data.daily_goal_minutes} min`,
      `<strong>Goal reached:</strong> ${data.goal_reached ? "Yes" : "No"}`,
      `<strong>Chances used:</strong> ${data.chances_used} / ${data.max_chances}`,
      `<strong>Session:</strong> ${active}`,
    ].join("<br>");
    // Only prefill the input when the user is not actively editing it.
    if (goalInput && document.activeElement !== goalInput) {
      goalInput.value = String(data.daily_goal_minutes);
    }
  } catch {
    el.textContent = "Backend offline. Run: python -m backend.main";
  }
}

async function saveDailyGoal() {
  const input = document.getElementById("goal-input");
  const msgEl = document.getElementById("goal-msg");
  const value = parseFloat(input.value);

  if (!Number.isFinite(value) || value <= 0) {
    msgEl.textContent = "Please enter a positive number.";
    msgEl.style.color = "#f87171";
    return;
  }

  msgEl.textContent = "Saving...";
  msgEl.style.color = "#94a3b8";

  try {
    const res = await fetch(`${BRIDGE_BASE_URL}/settings`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key: "daily_goal_minutes", value }),
    });
    if (!res.ok) {
      const errPayload = await res.json().catch(() => ({}));
      throw new Error(errPayload.error || `HTTP ${res.status}`);
    }
    msgEl.textContent = `Saved: ${value} min`;
    msgEl.style.color = "#4ade80";
    // Refresh the extension's cached settings and the status card.
    chrome.runtime.sendMessage({ type: "SYNC_CONFIG" }, () => loadStatus());
  } catch (err) {
    msgEl.textContent = `Error: ${err.message || err}`;
    msgEl.style.color = "#f87171";
  }
}

document.getElementById("save-goal-btn").addEventListener("click", saveDailyGoal);

document.getElementById("goal-input").addEventListener("keydown", (event) => {
  if (event.key === "Enter") saveDailyGoal();
});

document.getElementById("sync-btn").addEventListener("click", () => {
  chrome.runtime.sendMessage({ type: "SYNC_CONFIG" }, () => loadStatus());
});

document.getElementById("test-btn").addEventListener("click", () => {
  chrome.runtime.sendMessage({ type: "TRIGGER_TEST_REMINDER" });
});

loadStatus();
// PART A.1: Pure DOM renderer — no policy logic and no SQL.

class ReminderViewRenderer {
  constructor() {
    this.activeOverlay = null;
  }

  render(variantId, questionText, defaultValue, onSubmit) {
    this.destroy();

    const safeVariant = Number.isFinite(variantId) ? variantId : 1;
    const overlay = document.createElement("div");
    overlay.className = `rioc-overlay theme-${safeVariant}`;
    overlay.dataset.riocRole = "overlay";

    const modal = document.createElement("div");
    modal.className = `rioc-modal theme-${safeVariant}`;

    const promptEl = document.createElement("p");
    promptEl.textContent = questionText;

    const inputEl = document.createElement("input");
    inputEl.type = "number";
    inputEl.min = "0";
    inputEl.step = "0.5";
    inputEl.value = String(defaultValue ?? 0);

    const submitBtn = document.createElement("button");
    submitBtn.id = "submit-btn";
    submitBtn.type = "button";
    submitBtn.textContent = "Submit";

    submitBtn.addEventListener("click", () => {
      const value = this.readInputValue(modal);
      this.destroy();
      if (typeof onSubmit === "function") {
        onSubmit(value, safeVariant);
      }
    });

    inputEl.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        submitBtn.click();
      }
    });

    modal.appendChild(promptEl);
    modal.appendChild(inputEl);
    modal.appendChild(submitBtn);
    overlay.appendChild(modal);
    document.documentElement.appendChild(overlay);
    inputEl.focus();
    inputEl.select();

    this.activeOverlay = overlay;
    return overlay;
  }

  readInputValue(element) {
    const input = element?.querySelector('input[type="number"]');
    const parsed = parseFloat(input?.value ?? "0");
    return Number.isFinite(parsed) ? parsed : 0;
  }

  destroy() {
    if (this.activeOverlay && this.activeOverlay.parentNode) {
      this.activeOverlay.parentNode.removeChild(this.activeOverlay);
    }
    this.activeOverlay = null;
  }

  showNotice(text) {
    const toast = document.createElement("div");
    toast.className = "rioc-toast";
    toast.textContent = text;
    document.documentElement.appendChild(toast);
    setTimeout(() => {
      if (toast.parentNode) {
        toast.parentNode.removeChild(toast);
      }
    }, 4500);
  }
}

const renderer = new ReminderViewRenderer();

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === "SHOW_REMINDER") {
    renderer.render(
      message.variantId,
      message.questionText,
      message.defaultValue,
      (claimedMinutes, variantShown) => {
        chrome.runtime.sendMessage({
          type: "REMINDER_SUBMITTED",
          claimed_minutes: claimedMinutes,
          variant_shown: variantShown,
        });
      }
    );
    sendResponse({ ok: true });
  } else if (message?.type === "SHOW_REWARD_NOTICE") {
    renderer.showNotice(
      `Goal reached! Verified reading: ${message.minutes} min. Next reminder slower.`
    );
    sendResponse({ ok: true });
  } else if (message?.type === "DESTROY_REMINDER") {
    renderer.destroy();
    sendResponse({ ok: true });
  }
  return false;
});

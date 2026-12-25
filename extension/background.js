// PART A.2: Tab watcher, reminder scheduler, IPC bridge client, and browser executor.

const BRIDGE_BASE_URL = "http://127.0.0.1:18765";

const DEFAULT_SETTINGS = {
  ai_domains: ["chatgpt.com", "claude.ai", "deepseek.com", "gemini.google.com"],
  default_reminder_interval_minutes: 3,
  reward_reminder_interval_minutes: 5,
  reminder_interval_min_minutes: 2,
  reminder_interval_max_minutes: 5,
  missing_response_claimed_minutes: 0.0,
  max_chances: 3,
  daily_goal_minutes: 10.0,
  total_reminder_variants: 6,
};

const ALARM_PREFIX = "rioc-reminder-tab-";

function todayIsoDate() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

class ExtensionBridgeClient {
  constructor(baseUrl) {
    this.baseUrl = baseUrl;
    this.handlers = [];
  }

  onMessage(handler) {
    this.handlers.push(handler);
  }

  async send(message) {
    const res = await fetch(`${this.baseUrl}/message`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(message),
    });
    if (!res.ok) {
      throw new Error(`Bridge HTTP ${res.status}`);
    }
    const payload = await res.json();
    for (const handler of this.handlers) {
      handler(payload);
    }
    return payload;
  }
}

class ExtensionReminderScheduler {
  alarmName(tabId) {
    return `${ALARM_PREFIX}${tabId}`;
  }

  scheduleNext(tabId, intervalMinutes) {
    const delay = Math.max(1, Number(intervalMinutes) || 3);
    chrome.alarms.create(this.alarmName(tabId), { delayInMinutes: delay });
  }

  cancel(tabId) {
    chrome.alarms.clear(this.alarmName(tabId));
  }

  parseTabIdFromAlarm(alarmName) {
    if (!alarmName.startsWith(ALARM_PREFIX)) return null;
    const id = parseInt(alarmName.slice(ALARM_PREFIX.length), 10);
    return Number.isFinite(id) ? id : null;
  }
}

class ExtensionTabExecutor {
  closeTab(tabId) {
    chrome.tabs.remove(tabId).catch(() => {});
  }

  showRewardNotice(tabId, minutes) {
    chrome.tabs
      .sendMessage(tabId, {
        type: "SHOW_REWARD_NOTICE",
        minutes,
      })
      .catch(() => {});
  }

  showReminder(tabId, variantId, questionText, defaultValue) {
    chrome.tabs
      .sendMessage(tabId, {
        type: "SHOW_REMINDER",
        variantId,
        questionText,
        defaultValue,
      })
      .catch(() => {});
  }
}

class ExtensionTabWatcher {
  isTargetUrl(url, domains) {
    if (!url) return false;
    try {
      const host = new URL(url).hostname.toLowerCase();
      return domains.some((d) => {
        const domain = d.toLowerCase();
        return host === domain || host.endsWith(`.${domain}`);
      });
    } catch {
      return false;
    }
  }
}

const bridge = new ExtensionBridgeClient(BRIDGE_BASE_URL);
const scheduler = new ExtensionReminderScheduler();
const executor = new ExtensionTabExecutor();
const watcher = new ExtensionTabWatcher();

let currentSettings = { ...DEFAULT_SETTINGS };
let nextVariant = 1;

function handleBridgeDecision(msg) {
  if (msg?.type === "ConfigSynced" && msg.settings) {
    currentSettings = { ...DEFAULT_SETTINGS, ...msg.settings };
    chrome.storage.local.set({ settings: currentSettings });
    return;
  }
  if (msg?.type !== "EnforceDecision") {
    return;
  }

  if (Number.isFinite(msg.next_variant)) {
    nextVariant = msg.next_variant;
  }

  if (msg.decision === "CLOSE_TAB") {
    scheduler.cancel(msg.tab_id);
    executor.closeTab(msg.tab_id);
  } else if (msg.decision === "GRANT_REWARD") {
    executor.showRewardNotice(msg.tab_id, msg.reward_minutes);
    scheduler.scheduleNext(msg.tab_id, msg.interval_minutes);
  } else if (msg.decision === "CONSUME_CHANCE" || msg.decision === "WAIT") {
    scheduler.scheduleNext(msg.tab_id, msg.interval_minutes);
  }
}

bridge.onMessage(handleBridgeDecision);

async function syncConfig() {
  try {
    await bridge.send({ type: "ConfigRequested" });
  } catch {
    const stored = await chrome.storage.local.get("settings");
    if (stored.settings) {
      currentSettings = { ...DEFAULT_SETTINGS, ...stored.settings };
    }
  }
}

function trackTabIfTarget(tabId, url) {
  if (watcher.isTargetUrl(url, currentSettings.ai_domains)) {
    chrome.alarms.get(scheduler.alarmName(tabId), (existing) => {
      if (!existing) {
        scheduler.scheduleNext(tabId, currentSettings.default_reminder_interval_minutes);
      }
    });
  } else {
    scheduler.cancel(tabId);
  }
}

chrome.runtime.onInstalled.addListener(() => {
  syncConfig();
});

chrome.runtime.onStartup.addListener(() => {
  syncConfig();
});

chrome.tabs.onActivated.addListener(async ({ tabId }) => {
  try {
    const tab = await chrome.tabs.get(tabId);
    trackTabIfTarget(tabId, tab.url);
  } catch {
    // Tab may already be closed
  }
});

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.url || changeInfo.status === "complete") {
    trackTabIfTarget(tabId, changeInfo.url || tab.url);
  }
});

chrome.tabs.onRemoved.addListener((tabId) => {
  scheduler.cancel(tabId);
  bridge.send({ type: "TabClosedByUser", tab_id: tabId }).catch(() => {});
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  const tabId = scheduler.parseTabIdFromAlarm(alarm.name);
  if (tabId === null) return;

  try {
    const tab = await chrome.tabs.get(tabId);
    if (!watcher.isTargetUrl(tab.url, currentSettings.ai_domains)) {
      scheduler.cancel(tabId);
      return;
    }
    executor.showReminder(
      tabId,
      nextVariant,
      "Hey, how many minutes have you read today?",
      currentSettings.missing_response_claimed_minutes
    );
  } catch {
    scheduler.cancel(tabId);
  }
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.type === "REMINDER_SUBMITTED" && sender.tab?.id != null) {
    bridge
      .send({
        type: "ReminderSubmitted",
        tab_id: sender.tab.id,
        date: todayIsoDate(),
        claimed_minutes: Number(message.claimed_minutes ?? 0),
        variant_shown: Number(message.variant_shown ?? nextVariant),
      })
      .then((res) => sendResponse({ ok: true, decision: res }))
      .catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true;
  }

  if (message?.type === "SYNC_CONFIG") {
    syncConfig()
      .then(() => sendResponse({ ok: true, settings: currentSettings }))
      .catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true;
  }

  if (message?.type === "TRIGGER_TEST_REMINDER") {
    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      const active = tabs[0];
      if (!active?.id) {
        sendResponse({ ok: false, error: "No active tab." });
        return;
      }
      executor.showReminder(
        active.id,
        nextVariant,
        "Hey, how many minutes have you read today?",
        currentSettings.missing_response_claimed_minutes
      );
      sendResponse({ ok: true });
    });
    return true;
  }

  return false;
});

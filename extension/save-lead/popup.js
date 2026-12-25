const stateEl = document.getElementById("state");
const toggle = document.getElementById("toggle");

async function refresh() {
  try {
    const data = await chrome.storage.local.get({autoScanEnabled:false});
    const enabled = data.autoScanEnabled === true;
    stateEl.textContent = enabled ? "Automatic scan: ON" : "Automatic scan: OFF";
    stateEl.style.color = enabled ? "#16803c" : "#9a3412";
    toggle.textContent = enabled ? "Turn automatic scan OFF" : "Enable automatic scan";
    toggle.dataset.enabled = String(enabled);
  } catch (err) {
    stateEl.textContent = "Status error: " + (err?.message || String(err));
  }
}

toggle.addEventListener("click", async () => {
  toggle.disabled = true;
  try {
    const data = await chrome.storage.local.get({autoScanEnabled:false});
    const next = !data.autoScanEnabled;
    await chrome.storage.local.set({autoScanEnabled:next});
    await refresh();
  } catch (err) {
    stateEl.textContent = "Could not change status: " + (err?.message || String(err));
  } finally {
    toggle.disabled = false;
  }
});

document.getElementById("open").addEventListener("click", () => {
  chrome.runtime.sendMessage({type:"OPEN_SEARCHES"}, () => window.close());
});
document.getElementById("options").addEventListener("click", () => chrome.runtime.openOptionsPage());
refresh();

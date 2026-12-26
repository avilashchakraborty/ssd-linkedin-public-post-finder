const stateEl = document.getElementById("state");
const toggle = document.getElementById("toggle");
const statusEl = document.getElementById("scanStatus");

async function refresh() {
  try {
    const data = await chrome.storage.local.get({autoScanEnabled:false,lastAutoScan:null});
    const enabled = data.autoScanEnabled === true;
    stateEl.textContent = enabled ? "Automatic scan: ON" : "Automatic scan: OFF";
    stateEl.style.color = enabled ? "#16803c" : "#9a3412";
    toggle.textContent = enabled ? "Turn automatic scan OFF" : "Enable automatic scan";

    toggle.dataset.enabled = String(enabled);
    const s=data.lastAutoScan;
    statusEl.textContent=s ? "Last scan: "+new Date(s.at).toLocaleTimeString()+" · "+s.cards+" cards · "+s.saved+" saved · "+s.unknownTime+" unknown time · "+s.stale+" stale · "+s.duplicates+" duplicates · "+s.rejected+" rejected · "+s.errors+" errors"+(s.error?" — "+s.error:"")+(s.lastRejection?" — "+s.lastRejection:"")
      : "No scan reported. Open an eligible feed/search tab; enable only where permitted.";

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

chrome.storage.onChanged.addListener((changes,area)=>{if(area==="local"&&(changes.lastAutoScan||changes.autoScanEnabled)) refresh();});

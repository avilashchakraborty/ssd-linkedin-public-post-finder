async function refresh() {
  const s = await chrome.runtime.sendMessage({type:"GET_AUTO_STATE"});
  document.getElementById("state").textContent = s?.autoScanEnabled ? "Automatic scan: ON" : "Automatic scan: OFF";
  document.getElementById("toggle").textContent = s?.autoScanEnabled ? "Turn automatic scan OFF" : "Enable automatic scan";
}
document.getElementById("toggle").addEventListener("click", async () => {
  const s = await chrome.runtime.sendMessage({type:"GET_AUTO_STATE"});
  await chrome.runtime.sendMessage({type:"SET_AUTO_STATE",enabled:!s?.autoScanEnabled});
  await refresh();
});
document.getElementById("open").addEventListener("click", () => chrome.runtime.sendMessage({type:"OPEN_SEARCHES"}, () => window.close()));
document.getElementById("options").addEventListener("click", () => chrome.runtime.openOptionsPage());
refresh();
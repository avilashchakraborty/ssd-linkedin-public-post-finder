document.getElementById("open").addEventListener("click", () => {
  chrome.runtime.sendMessage({type:"OPEN_SEARCHES"}, () => window.close());
});
document.getElementById("options").addEventListener("click", () => chrome.runtime.openOptionsPage());

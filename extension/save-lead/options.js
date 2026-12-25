const DEFAULTS = {
  reminderEnabled:true, reminderMinutes:60, webAppUrl:"",
  searches:[
    {label:"Contract staffing buyers",query:'("looking for" OR "need" OR "seeking") ("contract staffing" OR "staff augmentation" OR "IT staffing")'},
    {label:"Contract developers",query:'("need contract developers" OR "looking for Java developers" OR "contract Python developers")'},
    {label:"Digital marketing buyers",query:'("looking for" OR "need") ("digital marketing agency" OR "SEO agency" OR "lead generation agency")'},
    {label:"Recruitment vendors",query:'("looking for" OR "need") ("recruitment partner" OR "staffing vendor" OR "manpower supplier")'},
    {label:"Hiring and contract roles",query:'("we are hiring" OR "hiring for") ("contract role" OR "contract developers" OR "staff augmentation")'}
  ]
};
async function load() {
  const s = await chrome.storage.sync.get(DEFAULTS);
  document.getElementById("enabled").checked = s.reminderEnabled;
  document.getElementById("minutes").value = s.reminderMinutes;
  document.getElementById("url").value = s.webAppUrl;
  document.getElementById("queries").value = JSON.stringify(s.searches,null,2);
}
document.getElementById("save").addEventListener("click", async () => {
  const status = document.getElementById("status");
  try {
    const searches = JSON.parse(document.getElementById("queries").value);
    if (!Array.isArray(searches) || !searches.every(x => x.label && x.query))
      throw new Error("Searches must contain label and query fields.");
    const s = {
      reminderEnabled:document.getElementById("enabled").checked,
      reminderMinutes:Math.max(15,Math.min(1440,Number(document.getElementById("minutes").value)||60)),
      webAppUrl:document.getElementById("url").value.trim(),
      searches
    };
    await chrome.runtime.sendMessage({type:"SAVE_SETTINGS",settings:s});
    if (!SERVER_URL && !s.webAppUrl) { status.textContent = "Saved. Web App URL abhi khaali hai."; return; }
    status.textContent = "Saved. Sheet test ho rahi hai...";
    await send({test:true});
    status.textContent = "Sheet jud gayi!";
  } catch (e) { status.textContent = "Error: " + e.message; }
});
load();
if (SERVER_URL) { const u = document.getElementById("url"); u.disabled = true; u.placeholder = "Zaroorat nahi, server se juda hai"; }

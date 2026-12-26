importScripts("key.js");

const DEFAULTS = {
  reminderEnabled: true,
  reminderMinutes: 60,
  autoScanEnabled: false,
  searches: [
    {label:"Contract staffing buyers", query:'("looking for" OR "need" OR "seeking") ("contract staffing" OR "staff augmentation" OR "IT staffing")'},
    {label:"Contract developers", query:'("need contract developers" OR "looking for Java developers" OR "contract Python developers")'},
    {label:"Digital marketing buyers", query:'("looking for" OR "need") ("digital marketing agency" OR "SEO agency" OR "lead generation agency")'},
    {label:"Recruitment vendors", query:'("looking for" OR "need") ("recruitment partner" OR "staffing vendor" OR "manpower supplier")'},
    {label:"Hiring and contract roles", query:'("we are hiring" OR "hiring for") ("contract role" OR "contract developers" OR "staff augmentation")'}
  ]
};

async function settings() {
  return await chrome.storage.sync.get(DEFAULTS);
}

async function openSearches() {
  const s = await settings();
  for (const item of s.searches || []) {
    const url = "https://www.linkedin.com/search/results/content/?keywords=" +
      encodeURIComponent(item.query) + "&sortBy=%22date_posted%22";
    await chrome.tabs.create({url, active:false});
  }
}

async function resetReminder() {
  const s = await settings();
  await chrome.alarms.clear("ssd-save-lead-reminder");
  if (s.reminderEnabled) {
    chrome.alarms.create("ssd-save-lead-reminder", {
      delayInMinutes: Math.max(15, Number(s.reminderMinutes) || 60),
      periodInMinutes: Math.max(15, Number(s.reminderMinutes) || 60)
    });
  }
}

chrome.runtime.onInstalled.addListener(async () => {
  const current = await chrome.storage.sync.get(null);
  await chrome.storage.sync.set({...DEFAULTS, ...current});
  const local = await chrome.storage.local.get({autoScanEnabled:false});
  await chrome.storage.local.set(local);
  await chrome.contextMenus.removeAll();
  chrome.contextMenus.create({
    id:"ssd-save-lead",
    title:"Save Lead to SSD Post Finder Leads",
    contexts:["selection"]
  });
  await resetReminder();
});

chrome.runtime.onStartup.addListener(resetReminder);

chrome.alarms.onAlarm.addListener(alarm => {
  if (alarm.name !== "ssd-save-lead-reminder") return;
  chrome.notifications.create("ssd-save-lead-notice", {
    type:"basic",
    iconUrl:"icon.png",
    title:"SSD Save Lead",
    message:"Time to review your newest LinkedIn searches."
  });
});

chrome.notifications.onClicked.addListener(async id => {
  if (id === "ssd-save-lead-notice") {
    await openSearches();
    chrome.notifications.clear(id);
  }
});

async function openSave(info) {
  const onPost = /linkedin\.com\/(posts|feed\/update)\//.test(info.pageUrl || "");
  await chrome.storage.session.set({draft:{text:info.selectionText || "", url:onPost ? info.pageUrl : ""}});
  await chrome.windows.create({url:"save.html", type:"popup", width:460, height:560});
}
chrome.contextMenus.onClicked.addListener(openSave);

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg?.type === "OPEN_SEARCHES") {
    openSearches().then(() => sendResponse({ok:true}));
    return true;
  }
  if (msg?.type === "SAVE_SETTINGS") {
    chrome.storage.sync.set(msg.settings).then(resetReminder)
      .then(() => sendResponse({ok:true}));
    return true;
  }
  if (msg?.type === "GET_AUTO_STATE") {
    chrome.storage.local.get({autoScanEnabled:false}).then(sendResponse);
    return true;
  }
  if (msg?.type === "SET_AUTO_STATE") {
    chrome.storage.local.set({autoScanEnabled:!!msg.enabled}).then(() => sendResponse({ok:true,enabled:!!msg.enabled}));
    return true;
  }
  if (msg?.type === "AUTO_SCAN_STATUS") {
    fetch(SERVER_URL,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({key:KEY,scan_status:msg.status||{}}),signal:AbortSignal.timeout(10000)})
      .then(()=>sendResponse({ok:true})).catch(()=>sendResponse({ok:false}));
    return true;
  }
  if (msg?.type === "AUTO_SAVE_BATCH") {
    const leads = Array.isArray(msg.leads) ? msg.leads.slice(0,50) : [];
    const payload = leads.map(x => ({
      key: KEY,
      auto_scan: true,
      name: x.author || "",
      text: x.text || "",
      url: x.url || "",
      headline: x.headline || "",
      company: x.company || "",
      location: x.location || "",
      original_published_at: x.original_published_at || ""
    }));
    (async () => {
      const results=[];
      for(const item of payload) {
        try {
          const response=await fetch(SERVER_URL,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(item),signal:AbortSignal.timeout(15000)});
          if(!response.ok) throw new Error("Saver HTTP "+response.status);
          results.push(await response.json());
        } catch(e) { results.push({ok:false,error:String(e)}); }
      }
      return results;
    })().then(results => sendResponse({ok:true,results}))
      .catch(error => sendResponse({ok:false,error:String(error)}));
    return true;
  }
});
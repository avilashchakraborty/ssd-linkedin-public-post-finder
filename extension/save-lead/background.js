const DEFAULTS = {
  reminderEnabled: true,
  reminderMinutes: 60,
  webAppUrl: "",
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
    title:"SSD Post Finder Leads",
    message:"Time to review your newest LinkedIn searches. Click to open them."
  });
});

chrome.notifications.onClicked.addListener(async id => {
  if (id === "ssd-save-lead-notice") {
    await openSearches();
    chrome.notifications.clear(id);
  }
});

// The link is confirmed in a small window, because a search page's address is not the post's link.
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
});

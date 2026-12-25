const SEARCHES = ['digital marketing agency', 'marketing agency', 'SEO agency', 'lead generation agency', 'staffing agency', 'staff augmentation'];
const searchUrl = need => 'https://www.linkedin.com/search/results/content/?keywords=' +
  encodeURIComponent(`"looking for" "${need}"`) + '&datePosted=%22past-24h%22&sortBy=%22date_posted%22';

function openSearches() {
  SEARCHES.forEach((need, i) => chrome.tabs.create({ url: searchUrl(need), active: i === 0 }));
}

async function setReminder() {
  const { remind = true } = await chrome.storage.local.get('remind');
  if (!remind) return chrome.alarms.clear('hourly');
  if (!await chrome.alarms.get('hourly')) chrome.alarms.create('hourly', { periodInMinutes: 60 });
}

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() =>
    chrome.contextMenus.create({ id: 'save', title: 'Save Lead', contexts: ['selection'] }));
  setReminder();
});
chrome.runtime.onStartup.addListener(setReminder);

async function openSave(info) {
  const onPost = /linkedin\.com\/(posts|feed\/update)\//.test(info.pageUrl || '');
  await chrome.storage.session.set({ draft: { text: info.selectionText || '', url: onPost ? info.pageUrl : '' } });
  chrome.windows.create({ url: 'save.html', type: 'popup', width: 460, height: 560 });
}
chrome.contextMenus.onClicked.addListener(openSave);

chrome.alarms.onAlarm.addListener(() => chrome.notifications.create('hourly', {
  type: 'basic', iconUrl: 'icon.png', title: 'Leads check karne ka time',
  message: 'Yahan click karo, saari LinkedIn searches khul jayengi.'
}));
chrome.notifications.onClicked.addListener(id => { chrome.notifications.clear(id); openSearches(); });
chrome.runtime.onMessage.addListener(m => { if (m === 'open') openSearches(); if (m === 'reminder') setReminder(); });

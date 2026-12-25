const el = id => document.getElementById(id);
chrome.storage.local.get(['endpoint', 'remind']).then(({ endpoint = '', remind = true }) => {
  el('endpoint').value = endpoint; el('remind').checked = remind;
});
el('open').addEventListener('click', () => chrome.runtime.sendMessage('open'));
el('remind').addEventListener('change', async () => {
  await chrome.storage.local.set({ remind: el('remind').checked });
  chrome.runtime.sendMessage('reminder');
});
el('f').addEventListener('submit', async e => {
  e.preventDefault();
  const endpoint = el('endpoint').value.trim();
  if (!/^https:\/\/script\.google\.com\/macros\/s\/[\w-]+\/exec$/.test(endpoint)) return show('URL /exec pe khatam hona chahiye.', false);
  await chrome.storage.local.set({ endpoint });
  show('Test ho raha hai...', true);
  try { await send({ test: true }); show('Sheet jud gayi!', true); } catch (err) { show(err.message, false); }
});

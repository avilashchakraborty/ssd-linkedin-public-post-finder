const el = id => document.getElementById(id);
chrome.storage.session.get('draft').then(({ draft }) => {
  if (draft) { el('text').value = draft.text; el('url').value = draft.url; }
});
el('f').addEventListener('submit', async e => {
  e.preventDefault();
  el('go').disabled = true; show('Save ho raha hai...', true);
  try {
    const r = await send({ url: el('url').value.trim(), name: el('name').value.trim(), text: el('text').value.trim() });
    show(r.duplicate ? 'Yeh lead pehle se sheet mein hai.' : 'Save ho gaya!', true);
    setTimeout(() => window.close(), 1500);
  } catch (err) { show(err.message, false); el('go').disabled = false; }
});

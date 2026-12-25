async function send(data) {
  const { webAppUrl: endpoint } = await chrome.storage.sync.get('webAppUrl');
  if (!endpoint) throw new Error('Pehle extension Settings mein Web App URL save karo.');
  let reply;
  try {
    const r = await fetch(endpoint, { method: 'POST', body: JSON.stringify({ key: KEY, ...data }) });
    reply = await r.json();
  } catch (e) {
    throw new Error('Sheet se jawab nahi aaya. Web app URL aur "Who has access: Anyone" check karo.');
  }
  if (!reply.ok) throw new Error(reply.error);
  return reply;
}
function show(text, good) {
  const s = document.getElementById('status');
  s.textContent = text; s.className = good ? 'good' : 'bad';
}

async function send(data) {
  const { webAppUrl: endpoint } = await chrome.storage.sync.get('webAppUrl');
  const target = SERVER_URL || endpoint;
  if (!target) throw new Error('Pehle extension Settings mein Web App URL save karo.');
  let reply;
  try {
    const r = await fetch(target, { method: 'POST', body: JSON.stringify({ key: KEY, ...data }) });
    reply = await r.json();
  } catch (e) {
    throw new Error(SERVER_URL ? 'Server ka saver jawab nahi de raha.' : 'Sheet se jawab nahi aaya. Web app URL aur "Who has access: Anyone" check karo.');
  }
  if (!reply.ok) throw new Error(reply.error);
  return reply;
}
function show(text, good) {
  const s = document.getElementById('status');
  s.textContent = text; s.className = good ? 'good' : 'bad';
}

async function send(data) {
  const { endpoint } = await chrome.storage.local.get('endpoint');
  if (!endpoint) throw new Error('Pehle extension icon dabao aur Web app URL save karo.');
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

// Reads only post cards already rendered in the normal LinkedIn feed/content-search page.
// No private endpoints, cookie access, CAPTCHA bypass, or stealth behaviour.
(() => {
  if (window.__ssdAutoCollectorInstalled) return;
  window.__ssdAutoCollectorInstalled = true;

  const SCAN_DELAY_MS = 8000;
  const CYCLE_MS = 60000;
  let running = false;
  let timer = null;
  let generation = 0;

  function clean(s) { return (s || "").replace(/\s+/g, " ").trim(); }

  function extractPostIdUrl(card) {
    const links = Array.from(card.querySelectorAll("a[href]"));
    for (const a of links) {
      const href = a.href || "";
      if (/linkedin\.com\/(?:posts\/|feed\/update\/)/i.test(href) &&
          /(?:activity|ugcPost|share)[-:]\d{19}/i.test(href)) {
        return href.split("?")[0].split("#")[0];
      }
    }
    const urn = card.getAttribute("data-urn") || card.querySelector("[data-urn]")?.getAttribute("data-urn") || "";
    const m = urn.match(/urn:li:activity:(\d{19})/);
    return m ? "https://www.linkedin.com/feed/update/urn:li:activity:" + m[1] + "/" : "";
  }

  // Only an absolute machine-readable time in the post actor's time metadata.
  // Do not use relative labels, edited/reposted metadata, or URL-ID age estimates.
  function originalTime(card) {
    const meta = card.querySelector(".update-components-actor__sub-description, .feed-shared-actor__sub-description");
    if (!meta || /(?:edited|reposted|reshared)/i.test(meta.innerText || "")) return "";
    const time = meta.querySelector("time[datetime]");
    const value = time?.getAttribute("datetime") || "";
    if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(value)) return "";
    return Number.isFinite(Date.parse(value)) ? value : "";
  }

  function extractCard(card) {
    const url = extractPostIdUrl(card);
    if (!url) return null;

    const textNode = card.querySelector(
      ".feed-shared-update-v2__description, .update-components-text, .feed-shared-text"
    );
    const text = clean(textNode ? textNode.innerText : card.innerText).slice(0, 5000);
    if (text.length < 35) return null;

    const author = clean(card.querySelector(
      ".update-components-actor__name, .feed-shared-actor__name, .update-components-actor__title"
    )?.innerText || "");
    const company = clean(card.querySelector(
      ".update-components-actor__description, .feed-shared-actor__description"
    )?.innerText || "");
    const location = clean(card.querySelector(
      ".update-components-actor__sub-description"
    )?.innerText || "");

    return {url, text, author, company, location, original_published_at:originalTime(card)};
  }

  function collect() {
    const selectors = [
      "div.feed-shared-update-v2",
      "div.occludable-update",
      "div[data-urn*='urn:li:activity']"
    ];
    const cards = new Set();
    for (const selector of selectors) {
      document.querySelectorAll(selector).forEach(el => cards.add(el));
    }
    const unique = new Map();
    for (const card of cards) { const lead=extractCard(card); if(lead && !unique.has(lead.url)) unique.set(lead.url,lead); }
    return {cards:cards.size, leads:Array.from(unique.values())};
  }

  function allowedPage() {
    return location.hostname === "www.linkedin.com" &&
      (/^\/feed(?:\/|$)/.test(location.pathname) || /^\/search\/results\/content(?:\/|$)/.test(location.pathname));
  }
  async function state() { return (await chrome.storage.local.get({autoScanEnabled:false})).autoScanEnabled === true; }
  async function report(status) {
    await chrome.storage.local.set({lastAutoScan:{...status, at:new Date().toISOString(), page:location.pathname}});
    chrome.runtime.sendMessage({type:"AUTO_SCAN_STATUS",status}).catch(()=>{});
  }
  async function scan() {
    if (running || !allowedPage()) return;
    running = true;
    const stats={cards:0,candidates:0,unknownTime:0,stale:0,sent:0,saved:0,duplicates:0,rejected:0,errors:0};
    try {
      if (!await state()) return;
      const result=collect(); stats.cards=result.cards; stats.candidates=result.leads.length;
      const now=Date.now();
      const eligible=result.leads.filter(lead=>{
        if (!lead.original_published_at) { stats.unknownTime++; return false; }
        const age=now-Date.parse(lead.original_published_at);
        if (age<0 || age>300000) { stats.stale++; return false; }
        return true;
      });
      if (eligible.length) {
        if (!await state()) return;
        stats.sent=Math.min(50,eligible.length);
        const reply=await chrome.runtime.sendMessage({type:"AUTO_SAVE_BATCH",leads:eligible.slice(0,50)});
        if (!reply?.ok || !Array.isArray(reply.results)) { stats.errors++; stats.error=reply?.error || "Saver did not respond"; }
        else for (const row of reply.results) {
          if (row?.duplicate) stats.duplicates++;
          else if (row?.ok) stats.saved++;
          else if (row?.rejected) {stats.rejected++; stats.lastRejection=row.rejected;}
          else {stats.errors++; stats.error=row?.error || "Saver error";}
        }
      }
      await report(stats);
    } catch (e) {
      stats.errors++; stats.error=String(e).slice(0,250); await report(stats).catch(()=>{});
    } finally { running=false; }
  }
  function cancel() { generation++; clearTimeout(timer); timer=null; }
  function schedule(delay=SCAN_DELAY_MS) {
    cancel();
    const ticket=generation;
    timer=setTimeout(async()=>{
      if(ticket!==generation || !await state() || !allowedPage()) return;
      if(running) {schedule(1000); return;}
      const start=Date.now();
      await scan();
      if(ticket!==generation || !await state() || !allowedPage()) return;
      timer=setTimeout(async()=>{
        if(ticket===generation && await state() && allowedPage()) location.reload();
      },Math.max(1000,CYCLE_MS-(Date.now()-start)-SCAN_DELAY_MS));
    },delay);
  }
  // A user may activate the switch long after document_idle. React immediately.
  chrome.storage.onChanged.addListener((changes,area)=>{
    if(area!=="local" || !changes.autoScanEnabled) return;
    if(changes.autoScanEnabled.newValue===true) schedule(1000);
    else cancel();
  });
  state().then(enabled=>{if(enabled && timer===null) schedule();});
})();

// Reads only post cards already rendered in the normal LinkedIn feed/content-search page.
// No private endpoints, cookie access, CAPTCHA bypass, or stealth behaviour.
(() => {
  if (window.__ssdAutoCollectorInstalled) return;
  window.__ssdAutoCollectorInstalled = true;

  const SCAN_DELAY_MS = 8000;
  const CYCLE_MS = 60000;
  let running = false;

  function clean(s) { return (s || "").replace(/\\s+/g, " ").trim(); }

  function extractPostIdUrl(card) {
    const links = Array.from(card.querySelectorAll("a[href]"));
    for (const a of links) {
      const href = a.href || "";
      if (/linkedin\\.com\\/(?:posts\\/|feed\\/update\\/)/i.test(href) &&
          /(?:activity|ugcPost|share)[-:]\\d{19}/i.test(href)) {
        return href.split("?")[0].split("#")[0];
      }
    }
    const urn = card.getAttribute("data-urn") || card.querySelector("[data-urn]")?.getAttribute("data-urn") || "";
    const m = urn.match(/urn:li:activity:(\\d{19})/);
    return m ? "https://www.linkedin.com/feed/update/urn:li:activity:" + m[1] + "/" : "";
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

    return {url, text, author, company, location};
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
    return Array.from(cards).map(extractCard).filter(Boolean);
  }

  async function scan() {
    if (running || !location.hostname.endsWith("linkedin.com")) return;
    running = true;
    try {
      const state = await chrome.runtime.sendMessage({type:"GET_AUTO_STATE"});
      if (!state?.autoScanEnabled) return;
      const leads = collect();
      if (leads.length) {
        await chrome.runtime.sendMessage({type:"AUTO_SAVE_BATCH", leads});
      }
    } catch (e) {
      console.warn("[SSD Auto Collector]", e);
    } finally {
      running = false;
    }
  }

  async function cycle() {
    await scan();
    const state = await chrome.runtime.sendMessage({type:"GET_AUTO_STATE"}).catch(() => null);
    if (state?.autoScanEnabled) {
      // Refresh the currently open LinkedIn feed/search page once per minute.
      setTimeout(() => location.reload(), Math.max(1000, CYCLE_MS - SCAN_DELAY_MS));
    }
  }

  setTimeout(cycle, SCAN_DELAY_MS);
})();
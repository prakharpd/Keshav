// Reads title, price and link from Amazon and Flipkart search result cards.
() => {
  const limit = 24;
  const out = [];
  const seen = new Set();
  const sponsored = (card) => Boolean(
    card.querySelector(
      '[aria-label*="Sponsored"], .s-sponsored-label-info-icon, .puis-sponsored-label-text'
    )
  );
  // Flipkart card text is full of UI labels ("Add to Compare"). The product name is in the link.
  const slugTitle = (href) => {
    const before = (href || '').split(/\/(?:p|dp)\//)[0];
    const slug = before.split('/').pop() || '';
    return slug.split('-').filter(Boolean).map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
  };
  const LABEL = /^(add to compare|currently unavailable|sponsored|bestseller|assured|ad)$/i;
  const push = (title, price, href) => {
    title = (title || '').replace(/\s+/g, ' ').trim();
    if ((!title || title.length < 25 || LABEL.test(title)) && /\/(?:p|dp)\//.test(href || '')) {
      title = slugTitle(href) || title;
    }
    price = (price || '').replace(/\s+/g, ' ').trim();
    href = (href || '').split('?')[0];
    const refAt = href.indexOf('/ref=');
    if (refAt !== -1) href = href.slice(0, refAt);
    if (!title || title.length < 12) return;
    if (!price || !/\d/.test(price)) return;
    if (!href || href.indexOf('http') !== 0) return;
    if (seen.has(href)) return;
    seen.add(href);
    out.push({title: title.slice(0, 160), price, url: href});
  };

  for (const card of document.querySelectorAll('[data-component-type="s-search-result"]')) {
    if (sponsored(card)) continue;
    // Amazon puts the brand in one heading and the product name in the next
    const name = [...card.querySelectorAll('h2')].map((h) => h.innerText.trim()).join(' ');
    const priceEl = card.querySelector('.a-price .a-offscreen, .a-price-whole');
    const linkEl = card.querySelector('h2 a, a[href*="/dp/"]');
    push(
      name,
      priceEl && priceEl.innerText,
      linkEl && linkEl.href
    );
    if (out.length >= limit) return out;
  }

  for (const card of document.querySelectorAll('[data-id]')) {
    const titleEl = card.querySelector('a[title], .KzDlHZ, .wjcEIp, .s1Q9rs');
    const priceEl = card.querySelector('.Nx9bqj, ._30jeq3, .hl05eU');
    const linkEl = card.querySelector('a[href*="/p/"], a[href*="/dp/"]');
    const title = (titleEl && (titleEl.getAttribute('title') || titleEl.innerText)) || '';
    push(title, priceEl && priceEl.innerText, linkEl && linkEl.href);
    if (out.length >= limit) return out;
  }

  // Flipkart class names drift. /p/ links + a rupee amount on the card do not.
  // When the page has product cards, lists outside them are filler with old prices.
  const hasCards = Boolean(document.querySelector('[data-id] a[href*="/p/"]'));
  for (const link of document.querySelectorAll('a[href*="/p/"]')) {
    const href = link.href || '';
    if (!/\/p\//.test(href)) continue;
    const own = link.closest('[data-id]');
    if (hasCards && !own) continue;
    let card = own || link;
    for (let i = 0; !own && i < 10 && card; i++) {
      card = card.parentElement;
      if (card && /₹/.test(card.innerText || '')) break;
    }
    const blob = ((card && card.innerText) || link.innerText || '');
    if (/^\s*sponsored/i.test(blob.slice(0, 80))) continue;
    if (/currently unavailable|out of stock|sold out/i.test(blob)) continue;
    let title = link.getAttribute('title') || '';
    if (!title && card) {
      const titled = card.querySelector('a[title], .KzDlHZ, .wjcEIp, .s1Q9rs');
      title = (titled && (titled.getAttribute('title') || titled.innerText)) || '';
    }
    if (!title) title = (link.innerText || '').split('\n')[0];
    const priceMatch = blob.match(/₹\s*[\d,]+/);
    push(title, priceMatch && priceMatch[0], href);
    if (out.length >= limit) return out;
  }
  return out;
}

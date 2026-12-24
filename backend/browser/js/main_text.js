// Reads the main text of a page. Skips ads and sponsored blocks.
() => {
  const adSel = [
    '.b_ad', '#b_pole', '.b_adLastChild', '.b_adSlug',
    '[data-tag="ad"]', '[data-ad]', '.ads-ad', '#tads', '#tadsb',
    '.cu-container', '[aria-label="Ad"]', '[aria-label="Ads"]',
    '[aria-label="Sponsored"]'
  ].join(', ');
  const skipHost = /zhihu\.com|baidu\.com|weibo\.com|bilibili\.com/i;
  const skip = (el) => {
    if (!el) return true;
    if (el.closest && el.closest(adSel)) return true;
    const href = ((el.querySelector && el.querySelector('a')) || {}).href || '';
    if (skipHost.test(href)) return true;
    const t = (el.innerText || '').trim().slice(0, 120).toLowerCase();
    if (/^(sponsored|ad\s*·|ads\b|promoted\b)/.test(t)) return true;
    return false;
  };
  const prefer = document.querySelectorAll(
    '#b_results > .b_algo, #b_results .b_ans, #rso .g, #wpc, .wtr_cond'
  );
  const nodes = prefer.length
    ? Array.from(prefer)
    : [document.querySelector('main, #b_content, #content, article') || document.body];
  const out = [];
  for (const node of nodes) {
    if (skip(node)) continue;
    const text = (node.innerText || '').trim();
    if (text.length >= 40) out.push(text);
  }
  return out.join('\n\n');
}

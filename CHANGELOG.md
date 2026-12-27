# Changelog

## v1.0.1 (27 December 2026)

Research digs much deeper, Stop works at once, and shopping answers are more reliable.

### Research mode (`/research`)

- **Reads 10 different websites.** It keeps searching until 10 websites have given facts. If a site
  blocks the app or has nothing useful, another one takes its place.
- **Asks more questions.** 5 or 6 per topic, one of them about criticism (before: 3 to 5).
- **More careful facts.** A fact is kept only if one place on the page says it with the same
  numbers. Text about a book or its author is left out.
- **Fuller report.** A new "In detail" part lists every fact under its question, with its sources.
  Repeated facts appear once, and every website that was read is listed.
- **Small models can't add things.** Their "Bottom line" is now built by code from facts found on
  the pages, not written by the model.
- **Honest about gaps.** The report says when fewer than 10 websites could be read. Only real
  disagreements are listed as criticism.
- **Better topic matching.** "History of Bhagwan Krishna" also accepts pages that just say "Krishna".
- **Research papers only.** Books and book reviews are no longer used as papers.
- **You can watch it.** It shows each site it opens and how many of the 10 are done.

**Good to know:** because it reads much more, research now takes about 10 minutes (before: about 2).
To read fewer or more websites, set `RESEARCH_SITES` in `.env`.

### Stop button

- Stop now works right away, even while the app is waiting for a model or a web page.
- Any part of an answer that is already on the screen stays there.

### Chatting

- Hello, thanks, goodbye and "how are you" get an instant reply without using the model.
  Stretched words like "yooooo" work too.
- If a model refuses a harmless short message, the app asks it once more.
- Messages like "hmm ok" no longer start a web search.

### Shopping

- Ask for the **cheapest** or the **most expensive**. The app sorts the prices itself.
- Cases and chargers are no longer shown as the product you asked for.
- "I phone" and "Mac Book" are understood.
- Amazon names now show the brand and the product together.
- Unrelated products are left out. If nothing matches, the app says so and looks elsewhere.
- If a shop shows nothing when asked to sort, the app reads it unsorted and tells you.

### Blocked websites

- Some sites refuse automated browsers. You now get one clear line instead of a long error.
- The app remembers that site and searches other websites for the answer.

### For developers

- Stop: slow work runs on a side thread (`backend/agent/stopping.py`).
- Research: browsing is in `backend/research/gather.py`, note taking in `study.py`.
- Small talk and chat replies: `backend/agent/small_talk.py` and `chat.py`.
- Picking products: `backend/web/shop_pick.py`. Refused sites: `backend/tools/refused.py`.
- New tests cover these changes. All 253 tests pass.

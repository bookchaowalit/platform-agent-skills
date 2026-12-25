---
name: seo-client-service
description: Run evidence-based SEO for a client site or our own — baseline from Search Console, technical checks, ranking or traffic drop diagnosis (อันดับตก, คนเข้าเว็บลด), page-group and title proposals, a prioritised fix list, monthly client reports, a monthly check of whether AI answers name the client, and before/after checks. Use when asked why search traffic changed, what to fix first, to prepare an SEO retainer report (รายงาน SEO รายเดือน), or to propose changes to existing pages. Not for writing new posts or a content calendar (content-distribution), redesigning pages (graphic-design or ux-review), or quoting the retainer (client-discovery-and-proposals).
---

# SEO Client Service

Say what the data shows, what it does not show, and the few changes worth
making. Read first, propose second, change only with permission.

## Workflow

1. **Set the scope.** Site, market, language, the pages that earn money, who
   approves changes, who owns the design, and which accounts we may read. Read
   the client's own notes and past reports first.
2. **Check the data.** For each source record the property, date range, last
   date with data and gaps. Search Console clicks and impressions are actuals
   for Google search. Traffic from SEO tools is an estimate. Never add the two
   together or show one as the other.
3. **Build the baseline.** Clicks, impressions, CTR and average position for
   the site, main page groups, queries, country and device. Compare equal
   lengths with the same weekdays, and leave out the last days that are still
   filling in. An export with unequal periods → use averages per day over whole
   weeks, say so, and ask for daily rows.
4. **Diagnose a change in this order.** Tracking or data gap → site change or
   outage → crawl, index, canonical, redirect or robots problem → season or
   lower demand (impressions fall, position holds) → our own title or snippet edit,
   then a result page change (both show as CTR falling while position holds;
   the edit date and the live result tell them apart) → competitor → search engine update. For each, write
   the evidence for and against.
5. **Check the pages.** On the pages in question: status, title and
   description, headings, canonical, structured data, internal links, content
   against the query's intent, phone speed, and whether the text is in the
   HTML that a crawler gets.
6. **Prioritise.** Score each fix by effect, confidence and effort. Give at
   most five now. Each has the page group, exact change, reason with figure,
   risk, rollback step and the date and measure to check. A cause still
   unknown is listed as an investigation with its next check instead.
7. **Change one group at a time**, after approval, and keep the old values.
   Leave a similar group unchanged to compare with; when the whole group is
   broken, fix it all and say the comparison is loose.
8. **Check and report.** Compare at the planned date and say improved, no
   clear change or worse. The monthly report has: what happened, why we think
   so, what was done, one fix list, what we need from the client and, once its
   questions are agreed, the AI answer check below. A
   one-off question gets a short reply in the same order; working notes and
   confidence scores stay internal.

## Monthly AI answer check

Does AI name this client when a buyer asks? Do this by hand, once a month, with
no paid tool.

1. **Agree 10 questions** with the client that a real buyer would ask, without
   the client's name in them. A local question names the client's area, never
   “near me”, which would test our own location. Keep the same wording every
   month. If a question must change, say so and start a new baseline.
2. **Ask each one** in ChatGPT, Gemini and Google AI Mode: a new chat each time,
   signed out or with memory off where the tool allows it, same language and
   location. Keep the first answer; do not ask again to get a better one.
3. **Record every answer** in the client's private folder: date, tool, question,
   whether the client is named, and every page cited (any site, or none).
4. **Report** the count per tool, the change since last month and one fix to
   make next. That fix counts toward the five in the fix list. No answers to
   support a fix → give none, and say what could not be checked.

Record, one row per question and tool (made-up data, then an empty row to copy):

| Date | Tool | Question | Client named | Pages cited |
| --- | --- | --- | --- | --- |
| 2030-02-04 | ChatGPT | Q1: Which shop repairs coffee machines in Chiang Mai? | Yes | `example.com/repair`, `example.org/shops` |
| 2030-02-04 | Gemini | Q1: Which shop repairs coffee machines in Chiang Mai? | No | none |
| | | | | |

Report table (made-up data):

| Tool | Named this month | Named last month | Change |
| --- | --- | --- | --- |
| ChatGPT | 3 of 10 | 2 of 10 | +1 |
| Gemini | 1 of 10 | 1 of 10 | 0 |
| Google AI Mode | 2 of 10 | not checked | no comparison |

> Next fix: add prices and service area to the repair page.
>
> AI answers differ between runs, so the same question can give another result
> today. A change of one or two is not a trend. We cannot promise that AI will
> name you.

- Always keep that note in the report, in the report's language.
- First month → call it the baseline and give no change.
- A tool is not available, or not all 10 were asked → write “not checked” or the
  real total, never 0.
- Work out the change only from questions the same tool answered in both months,
  and say how many when it is fewer than 10. None match → “no comparison”.
- Keep these counts apart from Search Console figures; they are not traffic.

## Decision rules

- During a broad search update → do not change the affected pages in reaction.
  Compare again a week or more after it ends. Undoing our own or the client's
  recent mistake is allowed; note that the update blurs the result.
- The request also asks for something outside SEO (colours, a rank by a date) →
  answer it in one line: who owns it, or why it cannot be promised.
- Pages cannot be fetched → diagnose from the data and list the page checks as
  not done.
- A few clicks or one keyword → report it as noise, not a trend.
- An earlier conclusion turns out wrong → withdraw it in writing and say what
  changed.
- Two causes fit the data → state both and the check that would separate them.
- The site's look belongs to someone else → propose text and structure only.
- Never promise a rank, date or traffic figure, or that AI will name the client. Give a range only when it is
  computed, and show how.
- No bought links, hidden text, copied pages, fake reviews or mass-made pages.
- Search Console access is missing → give the technical checks, list what
  cannot be concluded, and ask for read access.

## Handoff

Report the period and sources with their gaps, main finding with confidence,
fix list, changes made with old values, next check date, and decisions the
client or owner must make.

## Skill contract

- **Inputs:** the site and market, read access to Search Console or an export of it, the
  dates in question, known site changes, and who approves edits.
- **Tools:** Search Console or its export, an SEO data tool when the account has one, page
  fetches and a browser, ChatGPT, Gemini and Google AI Mode by hand for the AI answer
  check, `plain-writing` for the report. Client files stay in the private
  knowledge store (`clients/<client>/seo/`), never in this repository.
- **Outputs:** a baseline, a diagnosis with evidence for and against, a fix list of at most
  five items, and a report ready for the client.
- **Validation:** each figure names its source, dates and filter, compared periods have
  equal length and weekdays or are stated as averages per day, percentages recompute, and estimates are labelled.
- **Permissions:** reading and drafting are free; every edit to a site or CMS, paid data
  credits beyond the plan, new accounts and any reply or report to the client need the
  yes of the owner (the person running Solo Empire), and edits also need the client's yes.
- **Examples:** “อันดับเว็บร้านตกตั้งแต่ต้นเดือน ช่วยหาสาเหตุ” ·
  “ทำรายงาน SEO เดือนนี้ให้ลูกค้า” ·
  “Which five fixes should we do first on these category pages?”

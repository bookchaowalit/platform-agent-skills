---
name: design-direction
description: Choose how something should look and work before it is built - reads the business, the person using it and the brand, then proposes two or three clearly different directions and records why one was chosen. Covers websites, apps, dashboards, back-office systems, brands, portfolios, product showcases and decks. Use when starting or redesigning anything visual, when asked for a style, look, theme, creative direction or design brief (ออกแบบแนวไหนดี ขอหลายแบบ หน้าตาซ้ำกัน), when several roles need different screens, or when our works look alike. Not for writing the interface code (impeccable), laying out one poster (graphic-design) or auditing a running app (ux-review).
---

# Design Direction

## Overview

Keep the quality fixed and the appearance free. The quality floor (contrast, Thai
type, keyboard, phone widths, reduced motion) holds for every work. How a work looks,
how it is laid out and how much it moves follow from who uses it and for what, so two
works should only look alike when there is a reason.

The lists here are starting points, not a menu to stay inside. Mix them, break them
with a reason, or write a new language for one brand.

## Workflow

1. **Read what is true.** The product, its real screens and content, the brand's file and
   `DESIGN.md` if they exist, and the owner's recorded taste. An existing brand is a
   constraint; do not redesign it because a new look is more interesting.
2. **Name the person and the job.** Who opens this, where (phone in a stockroom, desk with
   two monitors), what they must finish, and what goes wrong if they misread it. One
   product can have several people: list each role that needs its own first screen.
3. **Get starting points.** Run `python3 scripts/direction.py suggest --domain <d> --role <r>`.
   It gives what the domain and role need, patterns that fit, languages that often fit, and
   one from outside the usual set. For a domain not in the list, answer the questions it prints.
4. **Look at real work.** Open three or more: two that do the same job, one from another
   field. Write the principle that makes each work and one fault. Never copy a layout,
   character, picture or wording.
5. **Settle the UX before the look.** First screen per role (`first_screens`), the main flow (`flow`), the patterns
   used, and the empty, loading, error and long-content states. Changing colour, font or
   corners is not a different experience.
6. **Write two or three directions.** Each is one idea with its language, layout, type,
   colour, imagery, motion and density, and what it gives up. Every pair must differ in at
   least three of these seven, layout or imagery among them. Small change inside a settled brand: one direction is
   enough; set `scope: extend` and say what stays (references are then optional, and
   matching a sibling is allowed).
7. **Choose.** Show the same real screen in each direction (a sketch, a comp or a quick page).
   Pick against the job, the brand and the cost to maintain. Record why, and why the others lost.
8. **Check the brief.** `python3 scripts/direction.py check brief.yaml`. It catches
   gaps, directions written as recolours of each other and a choice that repeats a sibling
   work. It reads words, not pictures: confirm the difference on the comps from step 7.
9. **Hand over.** The brief goes to the maker (the table below). When it is built, compare the
   real page with the brief, then have someone who did not make it judge it.

## Who does the rest

| Need | Skill or source |
|---|---|
| Composition, colour, hierarchy, posters, illustration style | `graphic-design` |
| Interface code, type setting, motion, components, tokens | `impeccable` |
| User flows, wireframes, screen inventory, interviews | `product-management` |
| Usability and state-by-state audit of the running app | `ux-review` |
| Pictures, 3D characters, video, brand files | `media-production` |
| Landing copy, campaign and channel | `content-distribution`, `plain-writing` |
| Release gate with screenshots | `qa-testing` |
| Quality rubric, brand files, owner's taste | knowledge store, `knowledge/taste/` |

## Decision rules

- Brand, function and trend disagree → function first, then brand, then trend.
- Work tool used all day → speed, density and sameness are its beauty; put the character in
  small places (empty states, icons, wording), not in the data.
- Page seen once → one strong idea and one real picture beat many effects.
- Same system, different roles → same data and components, different first screen, density
  and actions. Do not make one dashboard and hide parts of it.
- Mixing languages → take structure from one and at most two levers from another. Three
  languages in one screen is noise.
- Many works in a row → keep only what helps recognition constant (logo place, type), vary
  layout and imagery. A row of identical frames with new colours reads as one work.
- Motion → it must explain a change or a sequence. Content is there without it: never hide text
  until scroll, and never count numbers up from zero where a wrong number can be read.
- A look needs pictures we cannot make or may not use → choose another; no placeholder world.
- No strong reason for any direction → the brief is too thin; go back to step 2.

## Resources

- `references/contexts.yaml` - domains and roles: what the first screen answers, what to
  protect, patterns, what to avoid. Read the entry for the work at hand.
- `references/visual-languages.yaml` - visual languages as levers, with where each breaks.
- `references/patterns.yaml` - UX patterns by the job they do, and when not to use them.
- `references/showcase.md` - read when making a portfolio, product page, case study,
  digital card or CV.
- `references/brief-example.yaml` - a complete brief that passes the check.
- `scripts/direction.py` - `list`, `suggest`, `check`. Needs Python 3 and PyYAML; without
  them read the three lists by hand and use the example as the form.

To extend: add an entry to a list after it proved itself in a real work, and run
`tests/design_direction_test.py`. The lists are practitioner judgment, not measured facts.

## Skill contract

- **Inputs:** the product or idea, who uses it and for what, the brand's file if there is one,
  sibling works it must not be confused with, and real content or screens.
- **Tools:** `scripts/direction.py`, the references above, a browser for real references.
  Missing browser: say the references were not opened and do not describe them.
- **Outputs:** a brief file with roles, patterns, two or three directions, the choice and its
  reasons, and one comparable picture per direction.
- **Validation:** `direction.py check` passes, every reference was opened, and the built page was
  compared with the brief.
- **Permissions:** briefs and drafts are free; changing a settled brand, publishing, paid
  pictures and using someone else's mark need the owner's yes.
- **Examples:** “ออกแบบเว็บร้านมัทฉะให้หน่อย ขอหลายแนวก่อนเลือก” · “Our back office shows the
  accountant and the stockroom the same page; design it per role.”

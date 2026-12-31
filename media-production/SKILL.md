---
name: media-production
description: Plan, run, check and hand over video, image, sound, print and 3D work on Solo Empire's own production system (the prod CLI and its MCP tools) — choosing a tool or factory recipe, job files, versions, quality checks, usage rights and the delivery pack. Use when asked to make or edit a clip, ad, subtitles, voice-over, product pictures, print files or a 3D model (ตัดคลิป ใส่ซับ ทำโฆษณา ไฟล์พิมพ์), or to check media before a client gets it. Not for judging or designing the layout of a graphic (graphic-design), planning channels and posts (content-distribution), or recording an app walkthrough (flow-video).
---

# Media Production

Turn a brief into files that are right for where they will be used, that we
have the right to use, and that can be edited again.

## Workflow

1. **Fix the brief.** Who sees it, where it runs, length, sizes, language, the
   one message, the action, brand kit, deadline, and what must not change. Ask
   only for what changes the result. No brand kit → say the result is unbranded;
   never borrow another client's kit. The job is `<project>/<shot>`; most
   `prod ai <tool> <project> KEY=VALUE` commands name the shot themselves.
2. **Check the source.** List each file with its quality, owner, and permission
   for faces, voices, music, fonts, logos and stock. Missing permission is a
   blocker for delivery, not for a private draft.
3. **Pick the route.** Read the live list (`prod tools --json`, `prod factory
   list`, or MCP `prod_tools`, `prod_factories`); do not rely on memory. Prefer
   a factory when it matches the finished work, then single tools, then hand
   editing (`prod howto`). Note GPU, CPU or paid.
4. **Test small.** For a GPU job or a large set, run one short piece or low
   sample count first and look at it. Fix the input before making the full
   set. A job of a few seconds needs no trial.
5. **Run.** `prod push` the files, `prod run` or the tool's own command, then
   `prod status` and `prod log`. Queue long jobs with `--night`. A new run
   makes a new version; keep the old one.
6. **Look and listen.** Open the pictures and enough of the video to judge the
   start, middle, end and every cut. Check Thai spelling, names, prices and
   dates against the brief, lip and caption timing, faces and hands, and sound
   on small speakers.
7. **Check by tool.** `prod qc <job> --to <platforms>` for files that go to
   Instagram, Facebook, YouTube or TikTok. For the rest use what the tool
   wrote: `print.txt` and the proof for print, the loudness report and a listen
   for sound, the turntable and a test import for 3D. Then `prod score` as a
   hint, `prod rights` for models, music and licences, then `prod qa` for the
   verdict (READY, NEEDS A LOOK, BLOCKED).
8. **Hand over.** `prod deliver` packs finals, sources, licences and the
   checks. Open the pack: text inputs such as `menu.txt` may not be in it, so
   add them. Write what was made, versions, limits, the time spent and what
   still needs a yes.

## Decision rules

- Before a hand-over or a post: have the result judged with `$taste-and-judgment` (gate `client-delivery`), by someone
  other than its maker. Below the gate, fix the top gap or say so; never round a level up.
- `BLOCKED`, or a model whose licence does not allow the client's use → do not
  deliver; make it again with an allowed tool.
- `NEEDS A LOOK` → look at the file or point it names and write down what you
  saw. "Not shown to the client yet" stays open on a draft until the owner
  allows a review link.
- The files pass every check but the page looks half empty, small or crowded →
  change the content or the tool before handing over.
- A high score but it looks wrong → it is wrong.
- A real person's voice or face would be copied → written consent first.
- AI changed what a product looks like → use the tool that keeps the product's
  own pixels, or tell the client it is an illustration.
- The same failure twice → read `prod log`, change one input, and do not queue
  it a third time unchanged.
- Client files stay in the production storage, not in a git repository.
- A request the tools cannot do well (long acting, exact likeness) → say so at
  the brief and offer the closest thing they can do.

## Resources

- `operations/production/README.md` in the `platform-infra-kit` clone (on WSL;
  read it over `ssh wsl` from the Mac) — each command, its options and the
  format of its text input; search it for the tool chosen in step 3.
- `graphic-design` — brief and critique for layouts.
- `content-distribution` — captions, channels and the posting plan.

## Handoff

Report the job names and versions, where the files are, the qc and qa result,
rights still open, machine time, and the owner's next decision.

## Skill contract

- **Inputs:** the brief from step 1, source files, brand kit, permissions, and the budget if
  a paid tool may be used.
- **Tools:** the `prod` CLI on the Mac or WSL, or the MCP server `prod` (`prod_tools`,
  `prod_factories`, `prod_run`, `prod_status`, `prod_result`, `prod_qa`, `prod_deliver`).
  When neither is reachable, deliver the plan and exact commands and say nothing was made.
- **Outputs:** versioned final files in the asked sizes, editable sources, a rights list, a
  qa verdict and a delivery pack.
- **Validation:** each file passed the check for its kind in step 7, the qa verdict is READY or each open point is
  named, and a person or agent looked at the final files.
- **Permissions:** free local jobs and drafts can run without asking; paid cloud tools
  (state the estimate), share links, sending to a client, posting and deleting stored jobs
  need the owner's yes each time.
- **Examples:** “ตัดคลิปสัมภาษณ์นี้เป็นคลิปสั้น 3 คลิป ใส่ซับไทย” ·
  “ทำโฆษณาจากรูปสินค้า 5 รูป” · “Is this video ready to hand to the client?”

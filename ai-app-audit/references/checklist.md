# Checklist

Answer each line with **ok**, **finding**, **not applicable** or **not checked**, and name the proof.

## 1. Secrets

- No key, password or token in the source or its git history. A deleted key is still in the history: it must
  be rotated, not only removed.
- No server secret reaches the browser. Names that start with `NEXT_PUBLIC_`, `VITE_`, `EXPO_PUBLIC_` or
  `REACT_APP_` are built into the page. A Supabase service role key skips every row rule.
- Secret keys for AI, e-mail and payments stay on the server, with a spending limit at the provider. A key
  made to be public (a Stripe publishable key, a browser map key) may be in the page, limited to the app's
  own address where the provider allows it.

## 2. Sign-in and access rules

- Every server function checks who is calling. Hiding a button is not a check.
- The user or customer id comes from the session, never from the address, form or request body.
- Admin rights are stored where the user cannot edit them.
- Supabase: row level security is on for every table in an exposed schema, and each policy compares the row
  with the caller. A normal (permissive) policy with `using (true)` opens the rows to every role it
  names.
- Supabase: storage buckets, views and `security definer` functions were read too. They can go around the
  table rules.
- Another customer's record is refused. Try it only on an approved test copy with two made-up accounts.

## 3. Exposed data

- Lists and answers return only the fields the page needs.
- Logs, error pages and analytics hold no personal data or tokens.
- Uploaded files are private unless meant to be public, with limits on type and size.
- The privacy notice matches what is really collected, and data can be exported and deleted.

## 4. Payments and outside calls

- The amount is worked out on the server.
- Payment messages (webhooks) have their signature checked, and the same message twice has one effect.
- Access follows the payment provider's record, not the "success" page.

## 5. Dependencies

- A lockfile is in the source. Known serious faults in packages are fixed or explained.
- Package names are real and are the ones intended: AI tools sometimes invent a name that someone else then
  registers.

## 6. Data safety

- Backups exist, and one was restored. "The host does it" is not proof.
- Database changes are in migration files, and test and live databases are separate.

## 7. Errors and limits

- Failed outside calls time out, show a clear message, and do not lose what the user typed.
- Sign-in, forms and AI calls have rate limits.
- Someone is told when the app breaks.

## 8. Build and undo

- The app builds from a clean copy with the written steps.
- The version before can be put back, and someone knows how.
- The main paths have at least one test: sign up, pay, see own data, not see others' data.

## Severity

| Level | Meaning | When to fix |
|---|---|---|
| Critical | A stranger can read or change others' data, spend money, or take over the app now | Before anything else; consider closing the app until fixed |
| High | A signed-in user can do the same, or data can be lost for good | Before launch |
| Medium | Needs unusual conditions, or harms one user | Planned, with a date |
| Low | Good practice with little direct harm | When convenient |

Rate what can really happen in this app, not what the tool printed.

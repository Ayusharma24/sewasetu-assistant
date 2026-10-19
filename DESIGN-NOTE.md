# Design note: Sewa Setu, agent-ready

## The three decisions that mattered most

**1. The assistant is another way to apply, not another system.** Both MCP servers call the portal's own functions for validating, creating, withdrawing and deciding. I also tightened the shared rules where a form "naturally should" (IFSC required, names must be letters, a rejection needs a reason, one lock per mobile number so a double tap or an agent retry cannot create two applications), so the website and the assistant behave identically. The database stays the only system of record; an application made in either place is visible in both.

**2. Who the person is comes from the portal's sign-in, never from the model.** A citizen proves her mobile with an OTP on the portal's own page; the tools take no mobile number, so an assistant cannot act for anyone else. Each endpoint accepts only tokens issued for its own URL, role and scope, so a citizen's assistant does not see the officer's tools. The sign-in is checked on every call, so "end sign-in" on a shared phone or kiosk works at once. The declaration is not a flag the model can set: it needs the citizen's own words, saved in the audit trail, after the details and the declaration have been read back.

**3. The officer decides; the assistant prepares and records.** This is a different design from the citizen side. The queue is oldest first with flags the officer would otherwise have to hunt for: under the minimum age on the day of submission, no age proof, close to the 15-day limit. A case must be opened before it can be decided; a case that fails a check cannot be approved without an explicit override reason; a rejection needs a reason; text typed by applicants is fenced as data. Every decision is recorded against the officer's sign-in with the assistant named in the note.

## The one I would make differently

My evals are scripted replays: the sentences are written in advance, while the tool calls, sign-in and database checks are real. With more time I would run every invented person live through a real client with a small model and a limited number of turns, and tune the tool descriptions and error messages from where the model gets lost, as the Director will. I would also replace the age-proof upload link, which needs a human step outside the chat, with direct file handling for clients that can attach files.

## Open points for the department (not changed on purpose)

Deemed approval applies no eligibility check, and the data holds about 3,000 applications from people who were 58 or 59 when they applied. The officer tools flag such cases; whether the law's automatic approval should apply to them is the department's decision. All block officers share one login, so true per-officer identity needs the department's user list.

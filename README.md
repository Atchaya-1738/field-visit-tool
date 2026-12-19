# Field visit tool

A phone-friendly tool that tells a BDM which outlet to visit next and why, and records the conversation.

## Run
docker compose up --build
Open http://localhost:8000

    [Open the live app](https://field-visit-tool.onrender.com)
    
Free plan: the first load can take up to a minute, and saved visits reset when the app restarts.
**Try it:** choose BDM, pick a territory and save a visit. Then sign out, choose Manager, and see the visit and requests. Access code: DEMO-2026.

## Assumptions
- The data ends on 31 July 2026, so ranking treats that as today.
- Priority = lost billing plus 30% of usual billing, raised up to double by a 60-day visit gap.
- Checklists are drafts. Repeat visits are flagged, not deleted. Slash dates are day first.

## Screens
- BDM: ranked outlets with search and filters, billing chart, last promise, visit form.
- Manager: totals, territory table, missed priority outlets.

## Left out
- Login (anyone can pick any BDM), offline saving, real SMS (the owner code is shown on screen).
- GPS is recorded when allowed but not compared with the outlet location.
- Outlets with no billing have no revival ranking. Dues data was not provided.
- Saved visits are lost if the container is rebuilt.

## Next
Real checklists and dues, SMS confirmation, login, offline saving, permanent database, Tamil.

## Smart features
- **Before you go in:** a short brief per outlet from billing, visit gap and the last promise (rules, no AI needed).
- **Note assistant:** the BDM speaks (English or Tamil, browser dictation) or types a note, and the form is filled in for checking.
  It uses Claude when `ANTHROPIC_API_KEY` is set and simple keyword rules when it is not, so the app always runs.
- Everything is saved in SQLite. Locally and with Docker compose it survives restarts. On free hosting it resets when the app sleeps.
- Auth is left out on purpose, as the brief said to add it only if the design needs it.

## Deploy free (Render)
New Web Service, connect the repo, Language Docker, Free plan. Optionally add `ANTHROPIC_API_KEY` under Environment.

## Demo sessions and roles
- The first page asks for a name, a role (BDM or Manager) and, for BDMs, a territory. The access code is **DEMO-2026** and is shown on the page. Nothing is verified: it is a demo session, not authentication.
- **BDM:** ranked outlets, brief, dropdown visit form, optional English voice note, and "Ask manager" requests with the manager's reply as a status.
- **Manager:** dashboard only. Pending requests pop up on arrival. The manager can Approve, Decline or Reply, but cannot edit or delete any record. Visits saved by BDMs appear here straight away from the same database.
- Voice is English only and only turns speech into text in the browser. No audio is stored. Audio notes are a next step, pending a consent policy.

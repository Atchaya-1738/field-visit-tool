# AI usage

# AI usage

## Tools I used
- **Claude**: I used it for most of the work, in chat.
- **GitHub Codespaces**: I ran and tested the app here.

## What I used AI for
1. **Understanding the task.** I pasted the email and asked Claude to explain it and tell me what was missing. It pointed out that the checklists, dues and targets were not in the data, so I used these in my questions to you.
2. **Looking at the data.** Claude checked the four CSV files and found messy town names, three different date formats, 223 repeat visits and 108 outlets with no location. It also found that visits did not follow billing: July billers are 35% of outlets but got 34% of visits.
3. **Cleaning and ranking.** Claude wrote `clean.py` and `rank.py`. I ran both and checked that the row counts matched the files.
I ran clean.py and compared the counts with the source files: 820 outlets, 2,142 billing rows, 5,904 visits and 12 BDMs. They matched
I took the top-ranked outlet in Madurai (OA0215) and checked its billing in the CSV by hand. July was well below its usual months, so the "Down" label was right.
4. **Building the app.** Claude wrote the backend (FastAPI and SQLite) and the screens for BDMs and the manager.
I tested the app in Codespaces by saving a visit as a BDM and checking it on the manager dashboard. I then sent an "Ask manager" request, responded to it as the manager, and checked that the BDM saw the reply under My requests.
5. **Writing.** Claude drafted the README and this file. I edited them to match what I built.

## One place the AI was wrong
The first `clean.py` only handled two date formats. The outlet file has a third one (`22-Jul-21`), so **182 onboarding dates became blank and there was no error**. I caught it by counting blank values after cleaning. After the fix, no dates were blank and the range looked right (2019 to 2025).

## Choices I made myself
- The manager can **only view and respond**. He can approve, decline (a reason is required) or reply. He cannot edit or delete a BDM's visit, so the data stays reliable.
- The visit form uses **dropdowns** because a BDM on the road will not type much.
- There is **no real login**. The task said to add it only if the design needs it, so this is a demo session with a code shown on the page.
- **Voice is English only and text only.** I removed Tamil because it needs a paid AI key to work well. I did not store audio because recording a shop owner raises consent questions.
- The repo is **public**. Claude suggested private while I was building, but I chose public.
- AI inside the app is **optional**. The note feature uses Claude only if a key is set. Otherwise it uses simple rules, so the app always works.

## What I did not trust the AI on
- It could not know the real checklists, dues or approval rules, so I made assumptions and wrote them in the README.
- The ranking weights are my judgement and have not been tested with real BDMs.
- Some outlet map pins land in water, so I treat location as weak proof and use an owner code to confirm visits.

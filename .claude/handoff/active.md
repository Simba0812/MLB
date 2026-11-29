---
saved-at: 2026-11-29T02:30:53Z
saved-at-sha: 83da530
saved-at-branch: claude/new-session-qvr3jy
saved-from-cwd: /home/user/MLB
---

- **Pick up:** nothing is in flight. Everything is merged into main of Simba0812/MLB (through PR #172), and the game board is now the default view for everyone. Wait for the user's next request.
- **Workflow:**
  - Reply in Traditional Chinese.
  - Push back with data when something looks unreasonable.
  - Develop on `claude/new-session-qvr3jy`, then open a PR and merge into main. Merge when the user says 合併, or when the spec they gave is exact. Show screenshots before merging layout changes.
- **Never hand-edit generated files:** `index.html`, `大聯盟盲標對決單機.html`, `source/claude-artifact.html`.
  - Edit `source/template.html`, then run `python3 source/build.py`.
  - Keep `googlee3bb03dfbcab1ab4.html`.
- **Simulation must stay deterministic** (seeded mulberry32):
  - New features add no extra `rnd()` draws.
  - After any sim change, compare the old build against the new one over 200 MLB + 200 CPBL games. Copy rosters between the pages; see the scratchpad `tagcheck2.js` / `wallcheck.js` pattern.
- **Firebase:** the user does all console steps. If `firestore.rules` changes, wait for the user to say 「發布了」 before merging the web change. Never send the user's email to external services.
- **Board pacing (decided — don't relitigate):**
  - Normal speed on the board: hit 0.7 s, other plays 0.5 s.
  - Phones add 0.2 s per line; computers add nothing.
  - Exit velo / launch angle show for 1 s, or until the next hit replaces them. Launch angle shows only on hits; exit velo only where the play-by-play gives it (2B/HR).
  - After every decision (phone and PC), `bdPhoneFocus(true)` scrolls back to the line score.
- **Walls:** they only tilt the direction of extra-base hits, never the counts. The user declined having walls change scores.
- **Escape hatch:** `?beta=off` switches a browser back to the classic view (storage key `mlbBoard`).
- **Open offers** (unanswered):
  - A positive "computer/tablet shows the lineup" tip, or an FAQ entry. The home-page "建議用電腦" line was removed on purpose.
  - Fenway's center-field HR share looks high.
  - Fix the stale stats popup text about online double counting.
  - Save `cup1.json` to the repo.
  - Silver/bronze titles: the user still does the console steps.
  - Pending rules cleanup (Elo transition / `pwOK`) once clients update.

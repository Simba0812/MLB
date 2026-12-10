---
saved-at: 2026-12-10T10:20:07Z
saved-at-sha: ebcfbb6
saved-at-branch: claude/clever-edison-m88xv9
saved-from-cwd: /home/user/MLB
---

- **State:** every ranked fix is merged and deployed. That includes PR Simba0812/MLB#210: the midnight `vs`-merge fix, the forfeit claim only counting once it is credited, the reload-gone fix, no AFK strikes while the opponent is gone, and the `config/maint` maintenance window. Nothing is pending on the branch. Don't start new work unless the user asks.
- **Verify when the user follows up.** Read player docs with `scratchpad/ban/one.py` and check:
  - Pending wins settled after a reload (`pend` cleared): yc NFEB, 破腐珵珘 DNT8, 刘易斯顿 V65T, しーちゃん JYEJ.
  - The user's Console corrections, reminding them if any are missing:
    - yc `vt1wdIZZEra4iRYefrKVlJaLiPs2`: after NFEB settles, wins 69, losses 49, quit3 set to epoch.
    - 小雞逼逼 `EjZeIMzxj0dl1POe4B8M6XpUl1w2`, no-contest: rating 2782, games 107, losses 40, streak 2, quit3 epoch.
    - 銓儒 `hfJBwBEorYYWSEl85FprDsNHQ5R2`, no-contest: rating 1643, games 46, losses 16, streak 1, quit3 epoch.
- **Deploy protocol:** before any future merge, have the user set `config/maint` (`from`, `until`, `lead` in minutes, `on`). Merge only after the block window starts and the in-progress rooms are gone (check with `scratchpad/ban/idle.py`). Merge only when the user says 合併. Deploying mid-game strands rooms on mismatched builds (DGYM, 279B).
- **Settled; don't relitigate:**
  - 日出蛋餅's ~528 deduction stands.
  - Room 279B's root cause was the midnight `vs` bug, now fixed.
- **Standing rules:**
  - Reply in Traditional Chinese and push back with data.
  - Edit `source/template.html`, then run `python3 source/build.py`. Never edit generated files.
  - Display-only changes must not consume `rnd()`. `node replay_all.js` in the scratchpad must show 8 SAME.
  - Push only to this branch, via `gh api` REST.
  - The user does all Firebase Console work.
  - Never send the user's email anywhere.

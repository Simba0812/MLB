---
saved-at: 2026-12-08T16:40:46Z
saved-at-sha: e4bba24
saved-at-branch: claude/clever-edison-m88xv9
saved-from-cwd: /home/user/MLB
---

- **Pick up:** two client-only ranked fixes sit unmerged on `claude/clever-edison-m88xv9`: 56a0114 (after a reload, an opponent long gone counts as gone at once, not 90 s later) and e4bba24 (no AFK strikes while the opponent is gone; a refused forfeit claim isn't kept locally and shows its reason; "現在就判對手棄賽" retries at once). Merge only when the user says 合併, ideally at a quiet hour: each deploy mid-game puts live rooms on mismatched builds (room DGYM). No rules deploy is needed.
- **Unresolved:** in room 279B, 銓儒's forfeit claim/credit never went through. An emulator rebuild (`scratchpad/fbt/proj/t279.js`) shows the rules accept the claim, restamp and credit, so the cause is unknown. The new reason text should reveal it next time; ask players for a screenshot of it.
- **Console corrections the user was asked to make** (verify by reading the player docs with `scratchpad/ban/one.py`, then remind if missing):
  - yc `vt1wdIZZEra4iRYefrKVlJaLiPs2`: wins 68 / losses 50, quit3 → epoch. Rating and streak were already done.
  - 小雞逼逼 `EjZeIMzxj0dl1POe4B8M6XpUl1w2`, no-contest: rating 2782, games 107, losses 40, streak 2, quit3 → epoch.
  - 銓儒 `hfJBwBEorYYWSEl85FprDsNHQ5R2`, no-contest: rating 1643, games 46, losses 16, streak 1, quit3 → epoch.
- **しーちゃん (JYEJ):** both reports say she won. It settles automatically when she reopens the site; check that her pend cleared.
- **日出蛋餅 appeal:** answered that the ~528 deduction stands. It matches 10 seconds-long forfeit wins over 島職-夜貓轟雷市 plus 1 over CCY刷敗號; 文山蔣公 games were untouched. Don't relitigate unless new evidence appears.
- **Standing rules:**
  - Reply in Traditional Chinese and push back with data.
  - Edit `source/template.html`, then `python3 source/build.py`; never edit generated files.
  - `node replay_all.js` in the scratchpad must show 8 SAME.
  - Push only to this branch. PR/merge flow goes via `gh api`.
  - The user does all Firebase Console work.
  - Never send the user's email anywhere.

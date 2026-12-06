# UX walkthrough report

Method: local API with demo auth and a scripted mock engine, plus the web app from `main` at `fa87d79`. Playwright drove Chrome through the whole journey with two captains (alice, bob): logged out, login, crew, lobby, join, start, rounds, end, settle, bounty, captain stats, 404s, and a mobile pass. Screenshots and the raw log are in the session scratchpad (`shots/`, `walk2.out`).

Not covered: the real Privy login and wallet connect (needs a person), on-chain mode, and the Settle path with a halted crew (covered by unit tests, not the UI).

## The journey, step by step

| # | Screen | What happens | Verdict |
|---|---|---|---|
| 1 | Landing, logged out | Story, featured battle ("No battles yet"), two crews, partner logos | Clear. Two CTAs (Enter arena, Build a crew) compete; no "start here". |
| 2 | Lobby, logged out | Empty list, "How a battle runs", "Log in to create a battle" | OK. |
| 3 | Captain / New crew, logged out | Login gate plus wallet-or-email hint | Good: the hint says what each choice does. |
| 4 | Login, Captain, no crew | Headline is just "CAPTAIN" (and the small label above it is also "Captain"); stats all 0; ENS box | Weak: no name, no "what next". |
| 5 | New crew | Launch is disabled until a name is typed; after launch you land on Captain | Works. No confirmation, no next-step prompt. |
| 6 | Lobby, create battle | Creating lands you in the arena for battle #1 | Works, but the creator is **not** in the battle (see P0-3). |
| 7 | Arena, 1 crew | "Open seat VS Open seat. Waiting for 2 more crew(s)", all five creator buttons shown disabled | Confusing: your own crew is not there. |
| 8 | Bob joins (Lobby) | Choose crew in a dropdown, then press Join; Join is disabled with no explanation until a crew is chosen | Three steps and a hidden rule. |
| 9 | Ready, Start, Run rounds | READY, LIVE with timer, rounds update, score and chart move | State changes are right. Labels are wrong (P0-1, P0-2). |
| 10 | Tabs | Transactions fine; Risk fine; **Agent economy and ENS identity are empty** for user-made crews | Explain or hide (P1-4). |
| 11 | End, Settle | ENDED, End, SETTLING, Settle, COMPLETE with winner banner | State model works. Controls stay on screen after COMPLETE. |
| 12 | Bounty poster | "Bounty claimed #2 ... 0 bounty" | Correct but 0 bounty for a winner looks broken without the rule. |
| 13 | Captain after settle | Completed 1, best return -0.06%, history #2 Complete/lost, #1 Live | Correct and consistent. |
| 14 | Unknown battle | Title "CONNECTION LOST ... battle not found. Try again in a moment." | Wrong title and advice for a 404. |
| 15 | Mobile | Arena page is about 2,900 px tall | Too long (P1-6). |

## State management: what is right and what is not

Right:
- `arenaState` now gives one answer for badge, banner, timer and buttons. Observed transitions: WAITING, READY, LIVE, ENDED, SETTLING, COMPLETE, all correct.
- Captain stats count finished battles only, and say so.
- Lobby and captain history agree with the arena.

Not right:
- The side labels and seat colours come from the slot, not from the crew (P0-1).
- Round numbers disagree: header "Round 4", valuation "round 2", signal card "round 4".
- Controls are not state-aware after COMPLETE.
- Mock mode still uses on-chain wording (P0-2).

## Findings

### P0: wrong or misleading

1. **Crew labels follow the slot, not the crew.** The stage card says "RED TIDE · CREW A" above a crew named "Blue Horizon", and the score bar and chart legend swap names the same way. This happens whenever the first crew to join is not named "Red Tide". Any user-named crew ("Pirates") would show under "RED TIDE". Fix: label = the crew's own name; keep the slot only for colour.
2. **Mock mode claims on-chain checking.** "PORTFOLIO VALUE · CHECKED ON-CHAIN", "Balances match the executor on-chain" and "Reconciled snapshots" appear on simulated battles. In mock mode they must say "Simulated".
3. **The creator is not in their own battle.** After Create, the arena says "Waiting for 2 more crew(s)". You must go back to the lobby, pick your crew from a dropdown and press Join. Fix: the create form has "Your crew" and joins it automatically; the arena shows "Join with <crew>" to a logged-in captain who has a crew; the text counts the missing crews correctly.
4. **Wrong error page for a missing battle.** "CONNECTION LOST ... Try again in a moment" for a battle that does not exist. Fix: "Battle not found" with a lobby link; keep "connection lost" for real network errors.

### P1: confusing

1. **Creator controls.** Five buttons always visible; Settle is red even when disabled; they stay after COMPLETE. Fix: one primary "next step" button for the current state (Start, Run round, End, Settle), Auto-run as a small toggle, nothing after COMPLETE.
2. **Round numbers.** Show one "Round N" everywhere, per crew only when the crews differ.
3. **Captain header.** "CAPTAIN" twice and no name. Fix: ENS name, else "Captain #id", with the crew name under it.
4. **Empty tabs.** Agent economy and ENS identity are empty for user-made crews. Fix: when empty, show why ("Only crews the operator registers get ENS names. The demo crew Red Tide also runs a Hedera business."), and move both under a "More" tab.
5. **No "what next".** After creating a crew you land on Captain with nothing telling you to join or create a battle. Fix: a "Your next step" card driven by state: no crew, no battle, waiting for opponent, live, finished.
6. **Mobile arena.** Very long page: a 4-line mock banner, a wrapped 3-row nav, a tiny chart, a long timeline. Fix: one-line banner with a "?" for detail, chart collapsed under the stage cards, timeline limited to the latest 5 with "Show all".
7. **Duration shown as "0 min"** for short battles. Show seconds below a minute.
8. **Bounty rule.** The poster says "0 bounty" and nothing else. Explain: net return % x 1000, never negative.

### P2: polish

- The login prompt in demo mode is a browser `prompt()`; production uses Privy, so only demo is affected.
- First arena load shows a bare skeleton for a few seconds in dev.
- The only console errors were expected 404s for unknown battles and for crews without ENS records. The ENS 404 could return an empty result instead of an error.

## What should be hidden or wrapped

- Rules chips and the four-step explainer: already collapsed.
- Creator controls: only the current step.
- Tabs Agent economy, ENS identity: under "More", empty state with reason.
- Timeline: latest 5, "Show all".
- Mock banner: one line.

## Suggested build order

1. P0-1 to P0-4 (labels, mock wording, auto-join, 404 page).
2. P1-1 to P1-3 (controls, rounds, captain header).
3. P1-5 (next-step card) and P1-4 (tabs).
4. P1-6 to P1-8 and P2.

## Status after the build (re-walked with Playwright)

Fixed and re-checked: P0-1 crew labels (a crew named "Pirates" now shows as itself, "Crew B"); P0-2 simulated wording in mock battles; P0-3 creator auto-joins on "Create and join", arena shows "Join with <crew>"; P0-4 missing battle now says "Battle not found"; P1-1 one "Your move, creator" button, hidden after COMPLETE; P1-2 valuation line no longer shows a second round number; P1-3 captain header names the crew; P1-4 Agent economy and ENS moved into "Economy & ENS" with reasons for empty states; P1-5 "Next step" card on Captain; P1-6 one-line mock banner and timeline limited to the latest 8 rows; P1-7 durations in seconds under a minute; P1-8 bounty rule on the poster and as a tooltip.

Not done: the mobile chart is not collapsed under the stage cards; the nav still wraps on a 390 px screen; the ENS 404 for crews without records still logs a console error.

# GRANDLINE Art Bible v1.0 (summary for builders)

**AGENTIC TRADING ARENA** · *Rule the market. Earn your bounty.* · Status: creative direction locked.

This is a condensed record of the founder's Art Bible v1.0. It is the visual source of truth for illustrations, product screens and frontend work. Changes need explicit founder approval.

## Locked decisions
- Logo direction is locked. Use the supplied SVGs in `apps/web/public/brand/logo`; never redraw it.
- Art direction: 50% adventure-manga world and characters, 30% dramatic seinen ink detail, 20% brushwork and ink-wash restraint. These are proportions of influence, never copies: original world, characters, costumes and symbols only.
- Nautical manga universe is the storytelling layer. The trading terminal stays professional and data-first.

## Crews (storytelling identities only; they never imply a strategy is safer or more profitable)
| Side | Faction | Colour | Personality | Motifs |
|---|---|---|---|---|
| A | Red Tide | Crimson `#A92B2B` | Aggressive, decisive, opportunistic | Waves, movement, pressure |
| B | Blue Horizon | Deep blue (`horizon` token `#1F4E79`) | Calculated, patient, strategic | Navigation, distance, precision |

## Agent roles
- **Navigator**: market intelligence. Observant, curious. Compass, maps, currents, charts.
- **Trader**: proposals and execution prep. Decisive, energetic. Routes, exchange symbols, motion lines.
- **Riskmaster**: deterministic risk approval. Calm, authoritative. Shields, balance, boundaries.

Every character needs a distinct silhouette, face, personality, consistent costume, limited colour identity, B/W and colour versions, portrait/half/full-body refs and an expression sheet. The two crews differ in identity, not only clothing colour.

## Colour
Ink `#151515`, Parchment `#F3EBDD`, Paper `#FFFDF8`, Crimson `#A92B2B`, Antique Gold `#C59B50`, Slate `#5E646B`, Muted Ink `#38332E`, Line `#CFC4B2`. Plus Blue Horizon deep blue and conventional accessible green/red for market data (`up`/`down` tokens).
No purple or violet, no excessive neon, no cyberpunk or generic crypto gradients, no parchment texture on every screen. Black-and-white art is a first-class mode.

## Typography
Display Bebas Neue (Impact), editorial Noto Serif (Georgia), UI Inter (Arial), numbers IBM Plex Mono with tabular figures. No distressed or brush type in operational UI.

## Two UI layers
- **Manga storytelling**: landing hero, character intros, crew profiles, battle announcements, activity highlights, winner, bounty posters, empty states.
- **Professional trading**: balances, charts, market data, trade history, agent status, risk controls, execution records, wallet, leaderboards. Clean, dense, accessible, responsive.
- Never put elaborate manga backgrounds behind live charts, balances or execution data. The arena is a dark trading surface (`.arena-dark`).

## Frontend rules
Use brand tokens and supplied assets; keep character art separate from UI components; reusable crew/character components; never invent financial metrics or show illustrative data as live.
Suggested components (and where they live today): `CharacterPortrait` → `Character` in `components/Brand.tsx`; `CrewEmblem` → `components/Brand.tsx`; `CrewBattleCard`/`PortfolioPanel` → `CrewPanel` in the arena page; `BountyPoster` → `components/Poster.tsx`; agent roster → `components/Crew.tsx`.

## Reference art
PNG boards in `assets/brand-kit/generated-art` are concept references only. Their text, logos and data may be wrong. Do not ship them as production assets, and do not treat any character there that resembles an existing manga character as approved: the bible forbids copying existing IP.

## Production order
1. Character master sheets (three agents). 2. Signature ocean/ship/island environment. 3. Red Tide and Blue Horizon systems. 4. Landing hero, arena, leaderboard. 5. Bounty poster.

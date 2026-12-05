# Asset manifest (v2)

Status: **present** = shipped and used; **placeholder** = interim art, replace when final art exists; **missing** = called for by the kit, not in the repo.

## Present (apps/web/public/brand)

| Asset | Path | Used by |
|---|---|---|
| Primary logo (light, dark) | `logo/grandline-primary.svg`, `logo/grandline-primary-dark.svg` | Nav, footer |
| Emblem | `logo/grandline-emblem.svg` | Executor card in the agent flow |
| Crew emblems A/B | `crew-emblems/crew-a-emblem.svg`, `crew-b-emblem.svg` | Lobby, arena, landing |
| Characters (Navigator, Trader, Riskmaster x crew A/B) | `characters/*.svg` (6) | Arena crew stage, landing |
| Icons | `icons/favicon.svg`, `app-icon-light.svg`, `app-icon-dark.svg` | Metadata |
| Bounty poster template | `poster/bounty-poster-template.svg` | Bounty page |

## Styling (apps/web/brand, copied from kit)

| File | Purpose |
|---|---|
| `grandline-frontend-override.css` | Kit palette and type overrides |
| `BATTLE-MOTION-TOKENS.css` | Motion durations and easings; reduced-motion respected |

## Placeholder

| Asset | Where | Replace with |
|---|---|---|
| Hero scene (inline SVG, `components/HeroScene.tsx`) | Landing hero | Kit `arena-establishing-wide` art |

## Missing (per kit manifest)

- Trader and Riskmaster character sheets (poses beyond the single portrait)
- Environment art (arena wide, island, sea panels)
- Action art (swap, reject, halt, settle illustrations)
- Kit reference boards (`brand-boards`, `character-sheets`) are reference only, not shipped

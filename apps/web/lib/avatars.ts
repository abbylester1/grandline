// Captain pictures: the six painted characters and the two crew emblems. Ids match the API's AVATARS set.
export type Avatar = { id: string; label: string; src: string };
const role = (r: string, x: "a" | "b", crew: string): Avatar => ({ id: `${r}-${x}`, label: `${r[0].toUpperCase()}${r.slice(1)} · ${crew}`, src: `/brand/art/portrait-${r}-${x}.jpg` });
export const AVATARS: Avatar[] = [
  role("navigator", "a", "Red Tide"), role("trader", "a", "Red Tide"), role("riskmaster", "a", "Red Tide"),
  role("navigator", "b", "Blue Horizon"), role("trader", "b", "Blue Horizon"), role("riskmaster", "b", "Blue Horizon"),
  { id: "crew-a", label: "Red Tide emblem", src: "/brand/crew-emblems/crew-a-emblem.svg" },
  { id: "crew-b", label: "Blue Horizon emblem", src: "/brand/crew-emblems/crew-b-emblem.svg" },
];
export const avatarOf = (id: string | null | undefined) => AVATARS.find((a) => a.id === id) ?? null;

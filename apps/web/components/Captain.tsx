// Original abstract captain silhouette. Placeholder art until real character sheets exist (docs/PENDING.md A11).
// `box` lets a parent SVG (the poster) position this as a nested <svg> without extra wrappers.
export function CaptainArt({ className = "", tint = "#151515", box }: { className?: string; tint?: string; box?: { x: number; y: number; width: number; height: number } }) {
  return (
    <svg viewBox="0 0 200 260" className={className} {...(box ?? {})} role="img" aria-label="Captain silhouette">
      <defs>
        <pattern id="tone" width="6" height="6" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1" fill="#15151540" /></pattern>
      </defs>
      <path d="M20 250 C20 180 60 150 100 150 C140 150 180 180 180 250 Z" fill={tint} />
      <path d="M20 250 C20 180 60 150 100 150 C140 150 180 180 180 250 Z" fill="url(#tone)" />
      <ellipse cx="100" cy="100" rx="38" ry="46" fill="#F3EBDD" stroke={tint} strokeWidth="4" />
      <path d="M52 78 C60 20 140 20 150 78 C130 55 75 55 52 78 Z" fill={tint} />
      <path d="M30 70 L170 70 L150 52 L50 52 Z" fill="#A92B2B" stroke={tint} strokeWidth="3" />
      <path d="M62 105 L88 100 M112 100 L138 105" stroke={tint} strokeWidth="5" strokeLinecap="round" />
      <path d="M85 128 Q100 138 115 128" stroke={tint} strokeWidth="4" fill="none" strokeLinecap="round" />
    </svg>
  );
}

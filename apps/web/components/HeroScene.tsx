// Original interim hero environment: two crews' ships crossing at sea before an island. Built from the locked
// palette only (ink, parchment, crimson, gold, Blue Horizon blue). Listed as a placeholder in docs/v2/ASSET-MANIFEST.md
// until `arena-establishing-wide` artwork exists. Decorative: no prices, names or data are drawn into it.
export function HeroScene({ className = "" }: { className?: string }) {
  // Kit token values as hex: SVG presentation attributes (fill=, stroke=) do not resolve CSS var().
  const ink = "#151515", paper = "#FFFDF8", parch = "#F3EBDD", crimson = "#A92B2B", gold = "#C59B50", blue = "#1F4E79", line = "#CFC4B2";
  return (
    <svg viewBox="0 0 800 520" className={`gl-hero-scene ${className}`} role="img" aria-label="Two crews' ships cross at sea in front of an island under a setting sun">
      <defs>
        <pattern id="tone" width="6" height="6" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1" fill={ink} opacity=".16" /></pattern>
        <pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><line x1="0" y1="0" x2="0" y2="7" stroke={ink} strokeWidth="1.2" opacity=".55" /></pattern>
        <clipPath id="frame"><rect x="0" y="0" width="800" height="520" /></clipPath>
      </defs>
      <g clipPath="url(#frame)">
        {/* sky */}
        <rect width="800" height="520" fill={parch} />
        <rect width="800" height="300" fill="url(#tone)" />
        <circle cx="560" cy="250" r="118" fill={gold} opacity=".85" />
        <circle cx="560" cy="250" r="118" fill="url(#hatch)" opacity=".25" />
        {[0, 1, 2].map((i) => <line key={i} x1={430 - i * 30} x2={690 + i * 30} y1={190 + i * 26} y2={190 + i * 26} stroke={parch} strokeWidth="6" />)}
        {/* clouds as ink strokes */}
        <path d="M40 96 q60 -40 130 -6 q40 -30 96 6" fill="none" stroke={ink} strokeWidth="3" strokeLinecap="round" />
        <path d="M600 70 q50 -26 104 0 q30 -18 70 4" fill="none" stroke={ink} strokeWidth="2.5" strokeLinecap="round" />
        {/* island with watchtower */}
        <path d="M380 300 q40 -70 90 -78 q30 -40 70 -20 q60 -6 96 58 q30 10 52 40 Z" fill={ink} />
        <path d="M430 300 q40 -50 82 -60 q36 -6 60 14 q40 4 64 46 Z" fill="url(#hatch)" />
        <rect x="520" y="182" width="10" height="44" fill={ink} /><path d="M512 184 l13 -18 l13 18 Z" fill={crimson} />
        {/* horizon + sea */}
        <rect y="298" width="800" height="222" fill={paper} />
        <line x1="0" x2="800" y1="300" y2="300" stroke={ink} strokeWidth="3" />
        <g className="gl-hero-waves" stroke={ink} fill="none" strokeLinecap="round">
          {[330, 362, 398, 440, 486].map((y, i) => (
            <path key={y} d={`M${-40 + (i % 2) * 30} ${y} q25 -10 50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0 t50 0`} strokeWidth={1.4 + i * 0.5} opacity={0.35 + i * 0.12} />))}
        </g>
        <rect y="300" width="800" height="40" fill="url(#tone)" opacity=".6" />
        {/* Red Tide ship (left, nearer) */}
        <g className="gl-hero-ship gl-hero-ship--a" transform="translate(110 250)">
          <path d="M0 120 L250 120 L214 170 L36 170 Z" fill={ink} />
          <path d="M20 130 L232 130" stroke={line} strokeWidth="2" />
          <rect x="118" y="-60" width="7" height="182" fill={ink} />
          <path d="M126 -52 Q200 20 128 104 Z" fill={paper} stroke={ink} strokeWidth="3" />
          <path d="M117 -40 Q52 26 116 100 Z" fill={crimson} stroke={ink} strokeWidth="3" />
          <path d="M140 -20 Q170 26 134 74" fill="none" stroke={ink} strokeWidth="1.5" opacity=".5" />
          <path d="M125 -60 l34 9 l-34 9 Z" fill={crimson} />
        </g>
        {/* Blue Horizon ship (right, farther) */}
        <g className="gl-hero-ship gl-hero-ship--b" transform="translate(560 286) scale(.62)">
          <path d="M0 120 L250 120 L214 170 L36 170 Z" fill={ink} />
          <rect x="118" y="-60" width="7" height="182" fill={ink} />
          <path d="M117 -52 Q40 20 116 104 Z" fill={paper} stroke={ink} strokeWidth="4" />
          <path d="M126 -40 Q192 26 128 100 Z" fill={blue} stroke={ink} strokeWidth="4" />
          <path d="M118 -60 l-34 9 l34 9 Z" fill={blue} />
        </g>
        {/* ink wake between the crews */}
        <path d="M330 420 q90 -24 230 -44" fill="none" stroke={ink} strokeWidth="2" strokeDasharray="2 10" strokeLinecap="round" />
        <rect x="6" y="6" width="788" height="508" fill="none" stroke={ink} strokeWidth="6" />
      </g>
    </svg>
  );
}

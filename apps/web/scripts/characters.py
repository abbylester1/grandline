"""Generate the six crew character cards (public/brand/characters/*.svg).

Original manga-style portraits, hand-built from simple shapes. One layout grid for all six so nothing collides:
  header 0-76 (crew line + label) | figure 76-424 (clipped) | name band 424-480.
Each role has its own silhouette, face and prop; each crew its own palette, skin tones and hair.
Run: python3 apps/web/scripts/characters.py
"""
from pathlib import Path

INK, PAPER, PARCH, TONE = "#151515", "#FFFDF8", "#F3EBDD", "#E7D9C4"
CRIMSON, GOLD, SLATE, NAVY = "#A92B2B", "#C59B50", "#5E646B", "#1F4E79"
ROLE_BAR = {"navigator": GOLD, "trader": CRIMSON, "riskmaster": SLATE}
OUT = Path(__file__).resolve().parents[1] / "public/brand/characters"


def card(role: str, crew: str, figure: str, bg: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="400" height="480" viewBox="0 0 400 480" role="img" aria-label="{role.title()}, Crew {crew}">
<defs>
  <pattern id="dots" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.6" fill="{INK}" opacity=".22"/></pattern>
  <pattern id="dots-l" width="6" height="6" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.1" fill="{INK}" opacity=".18"/></pattern>
  <clipPath id="fig"><rect x="0" y="76" width="400" height="348"/></clipPath>
</defs>
<rect width="400" height="480" fill="{PARCH}"/>
<g clip-path="url(#fig)">
{bg}
{figure}
</g>
<rect x="0" y="0" width="400" height="76" fill="{PARCH}"/>
<rect x="20" y="20" width="360" height="8" fill="{ROLE_BAR[role]}"/>
<text x="22" y="58" font-family="Arial,sans-serif" font-size="17" font-weight="700" letter-spacing="3" fill="{INK}">GRANDLINE / CREW {crew}</text>
<line x1="0" y1="76" x2="400" y2="76" stroke="{INK}" stroke-width="3"/>
<rect x="0" y="424" width="400" height="56" fill="{PARCH}" stroke="{INK}" stroke-width="3"/>
<text x="22" y="463" font-family="Impact,sans-serif" font-size="30" letter-spacing="1" fill="{INK}">{role.upper()}</text>
</svg>
"""


# ---------- backgrounds ----------
def speedlines(cx=200, cy=230, n=36, color=INK):
    import math
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x1, y1 = cx + 170 * math.cos(a), cy + 170 * math.sin(a)
        x2, y2 = cx + 330 * math.cos(a), cy + 330 * math.sin(a)
        out.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="{color}" stroke-width="{1.5 + (i % 3)}" opacity=".18"/>')
    return "\n".join(out)


def bg_sun(color):  # rising-sun disc in screentone
    return f'<circle cx="200" cy="230" r="150" fill="{color}" opacity=".35"/><circle cx="200" cy="230" r="150" fill="url(#dots)"/>'


# ---------- shared anatomy ----------
def head(skin, jaw="M132 210 Q130 300 200 312 Q270 300 268 210 Q268 128 200 126 Q132 128 132 210 Z"):
    neck = f'<path d="M176 290 L224 290 L230 336 L170 336 Z" fill="{skin}" stroke="{INK}" stroke-width="7"/>'
    shade = '<path d="M176 300 L224 300 L226 322 L174 322 Z" fill="url(#dots-l)"/>'
    return neck + shade + f'<path d="{jaw}" fill="{skin}" stroke="{INK}" stroke-width="8"/>' \
        + f'<path d="M134 214 Q150 290 200 308" fill="none" stroke="{INK}" stroke-width="0"/>' \
        + '<path d="M246 232 Q262 270 236 296 Q258 262 246 232 Z" fill="url(#dots-l)"/>'  # cheek shadow


def ears(skin):
    return (f'<path d="M134 204 Q116 200 118 224 Q122 246 138 244" fill="{skin}" stroke="{INK}" stroke-width="6"/>'
            f'<path d="M266 204 Q284 200 282 224 Q278 246 262 244" fill="{skin}" stroke="{INK}" stroke-width="6"/>')


def eyes(kind, iris=INK):
    if kind == "sharp":  # narrow, looking up-right: the navigator
        return (f'<path d="M152 206 Q170 194 188 204 L184 212 Q168 206 154 212 Z" fill="{INK}"/>'
                f'<path d="M212 204 Q230 194 248 206 L246 212 Q232 206 216 212 Z" fill="{INK}"/>'
                f'<circle cx="178" cy="206" r="3" fill="{PAPER}"/><circle cx="238" cy="206" r="3" fill="{PAPER}"/>'
                f'<path d="M150 188 L190 182 M210 182 L250 188" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>')
    if kind == "smirk":  # wide eyes with glint, one brow raised: the trader
        return (f'<ellipse cx="170" cy="210" rx="12" ry="15" fill="{PAPER}" stroke="{INK}" stroke-width="5"/>'
                f'<ellipse cx="232" cy="210" rx="12" ry="15" fill="{PAPER}" stroke="{INK}" stroke-width="5"/>'
                f'<circle cx="172" cy="213" r="7" fill="{iris}"/><circle cx="234" cy="213" r="7" fill="{iris}"/>'
                f'<circle cx="175" cy="209" r="2.6" fill="{PAPER}"/><circle cx="237" cy="209" r="2.6" fill="{PAPER}"/>'
                f'<path d="M152 186 Q170 180 186 190" stroke="{INK}" stroke-width="7" fill="none" stroke-linecap="round"/>'
                f'<path d="M216 180 Q234 166 252 178" stroke="{INK}" stroke-width="7" fill="none" stroke-linecap="round"/>')
    # "stern": heavy flat brows, small pupils: the riskmaster
    return (f'<path d="M150 192 L190 200 M210 200 L250 192" stroke="{INK}" stroke-width="11" stroke-linecap="round"/>'
            f'<path d="M156 212 L188 212" stroke="{INK}" stroke-width="5"/><path d="M212 212 L244 212" stroke="{INK}" stroke-width="5"/>'
            f'<circle cx="174" cy="216" r="5" fill="{INK}"/><circle cx="228" cy="216" r="5" fill="{INK}"/>')


def mouth(kind):
    return {
        "sharp": f'<path d="M186 268 Q200 262 214 268" fill="none" stroke="{INK}" stroke-width="5" stroke-linecap="round"/>',
        "smirk": f'<path d="M178 262 Q204 282 228 256" fill="none" stroke="{INK}" stroke-width="6" stroke-linecap="round"/><path d="M226 254 L232 262" stroke="{INK}" stroke-width="5"/>',
        "stern": f'<path d="M180 270 L220 270" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>',
    }[kind]


def nose():
    return f'<path d="M200 224 L192 248 L204 250" fill="none" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'


# ---------- roles: body + headwear + prop ----------
def navigator(c):
    coat = (f'<path d="M52 430 Q60 340 130 318 L170 330 L200 392 L230 330 L270 318 Q340 340 348 430 Z" fill="{c["coat"]}" stroke="{INK}" stroke-width="9"/>'
            f'<path d="M130 318 L154 286 L176 334 Z M270 318 L246 286 L224 334 Z" fill="{c["trim"]}" stroke="{INK}" stroke-width="7"/>'  # high collar
            f'<path d="M200 392 L200 430" stroke="{INK}" stroke-width="6"/><circle cx="186" cy="404" r="5" fill="{GOLD}" stroke="{INK}" stroke-width="3"/><circle cx="214" cy="404" r="5" fill="{GOLD}" stroke="{INK}" stroke-width="3"/>'
            f'<path d="M80 420 Q90 360 130 330" fill="none" stroke="{INK}" stroke-width="3" opacity=".5"/><path d="M70 430 Q76 370 120 336 L104 430 Z" fill="url(#dots)"/>')
    hat = (f'<path d="M104 152 Q200 96 296 152 Q260 134 200 138 Q140 134 104 152 Z" fill="{c["hat"]}" stroke="{INK}" stroke-width="8"/>'
           f'<path d="M138 140 Q150 92 200 88 Q250 92 262 140 Q200 124 138 140 Z" fill="{c["hat"]}" stroke="{INK}" stroke-width="8"/>'
           f'<path d="M140 138 Q200 122 260 138" fill="none" stroke="{c["trim"]}" stroke-width="7"/>'
           f'<path d="M196 104 l4 -12 l4 12 l12 0 l-10 7 l4 12 l-10 -7 l-10 7 l4 -12 l-10 -7 Z" fill="{GOLD}" stroke="{INK}" stroke-width="2.5"/>')
    # raised arm holding a spyglass up and right, clear of the face
    prop = (f'<path d="M304 380 Q344 318 336 270" fill="none" stroke="{INK}" stroke-width="30" stroke-linecap="round"/>'
            f'<path d="M304 380 Q344 318 336 270" fill="none" stroke="{c["coat"]}" stroke-width="20" stroke-linecap="round"/>'
            f'<circle cx="336" cy="262" r="15" fill="{c["skin"]}" stroke="{INK}" stroke-width="6"/>'
            # spyglass tilts up and away from the face
            f'<g transform="rotate(28 336 256)"><rect x="325" y="186" width="22" height="70" fill="{GOLD}" stroke="{INK}" stroke-width="6"/>'
            f'<rect x="321" y="154" width="30" height="36" fill="{GOLD}" stroke="{INK}" stroke-width="6"/><rect x="325" y="216" width="22" height="8" fill="{INK}"/></g>')
    return coat, hat, prop


def trader(c):
    body = (f'<path d="M58 430 Q66 346 136 324 L200 340 L264 324 Q334 346 342 430 Z" fill="{c["shirt"]}" stroke="{INK}" stroke-width="9"/>'
            f'<path d="M58 430 Q66 346 136 324 L168 336 L176 430 Z" fill="{c["coat"]}" stroke="{INK}" stroke-width="8"/>'  # open vest L
            f'<path d="M342 430 Q334 346 264 324 L232 336 L224 430 Z" fill="{c["coat"]}" stroke="{INK}" stroke-width="8"/>'  # open vest R
            f'<path d="M180 340 L200 372 L220 340" fill="none" stroke="{INK}" stroke-width="5"/><path d="M66 430 Q72 370 130 340 L150 430 Z" fill="url(#dots)"/>'
            f'<path d="M170 380 L176 430 M230 380 L224 430" stroke="{c["trim"]}" stroke-width="6"/>')
    # cutlass slung behind the right shoulder, entirely right of the head
    blade = (f'<path d="M292 424 L352 214 Q360 200 356 230 L304 424 Z" fill="{PAPER}" stroke="{INK}" stroke-width="6"/>'
             f'<path d="M282 360 L322 372" stroke="{INK}" stroke-width="10" stroke-linecap="round"/><path d="M282 360 L322 372" stroke="{GOLD}" stroke-width="5" stroke-linecap="round"/>')
    band = (f'<path d="M132 178 Q200 156 268 178 L268 194 Q200 172 132 194 Z" fill="{c["trim"]}" stroke="{INK}" stroke-width="6"/>'
            f'<path d="M268 186 Q292 176 304 150 M268 190 Q296 190 312 172" fill="none" stroke="{INK}" stroke-width="14" stroke-linecap="round"/>'
            f'<path d="M268 186 Q292 176 304 150 M268 190 Q296 190 312 172" fill="none" stroke="{c["trim"]}" stroke-width="7" stroke-linecap="round"/>')
    # raised left hand flipping a coin, outside the head outline
    coin = (f'<path d="M100 424 Q84 360 96 316" fill="none" stroke="{INK}" stroke-width="30" stroke-linecap="round"/>'
            f'<path d="M100 424 Q84 360 96 316" fill="none" stroke="{c["skin"]}" stroke-width="20" stroke-linecap="round"/>'
            f'<circle cx="96" cy="306" r="16" fill="{c["skin"]}" stroke="{INK}" stroke-width="6"/>'
            f'<ellipse cx="88" cy="258" rx="17" ry="17" fill="{GOLD}" stroke="{INK}" stroke-width="6"/><text x="88" y="265" text-anchor="middle" font-family="Impact,sans-serif" font-size="18" fill="{INK}">$</text>'
            f'<path d="M66 238 l-8 -6 M88 230 l0 -10 M110 238 l8 -6" stroke="{INK}" stroke-width="4" stroke-linecap="round"/>')
    return body + blade, band, coin


def riskmaster(c):
    body = (f'<path d="M44 430 Q50 346 132 320 L200 336 L268 320 Q350 346 356 430 Z" fill="{c["coat"]}" stroke="{INK}" stroke-width="9"/>'
            f'<path d="M258 318 Q330 312 352 360 Q324 352 298 360 Q280 336 258 318 Z" fill="{SLATE}" stroke="{INK}" stroke-width="7"/>'  # shoulder plate
            f'<path d="M268 334 L338 352" stroke="{INK}" stroke-width="3"/><path d="M190 336 L200 430 L210 336" fill="none" stroke="{c["trim"]}" stroke-width="8"/>'
            f'<path d="M300 430 Q310 380 344 364 L350 430 Z" fill="url(#dots)"/>')
    # shield held in front of the lower left torso, below the jaw line
    shield = (f'<path d="M56 318 L144 318 L144 372 Q144 414 100 430 Q56 414 56 372 Z" fill="{PAPER}" stroke="{INK}" stroke-width="8"/>'
              f'<path d="M100 330 L100 414 M68 368 L132 368" stroke="{c["trim"]}" stroke-width="11"/>'
              f'<path d="M62 324 L138 324" stroke="{INK}" stroke-width="3" opacity=".5"/>')
    return body, "", shield


# ---------- hair / headwear per character ----------
HAIR = {
    "nav-A": lambda c: f'<path d="M136 196 Q138 150 176 146 L170 172 L190 150 L194 176 L214 150 L218 174 L240 150 L236 178 L262 158 Q268 176 264 198 Q240 168 200 168 Q160 168 136 196 Z" fill="{INK}"/>',
    "nav-B": lambda c: (f'<path d="M136 200 Q134 150 200 146 Q266 150 264 200 Q250 168 200 166 Q150 168 136 200 Z" fill="{c["hair"]}" stroke="{INK}" stroke-width="6"/>'
                        f'<path d="M136 200 Q118 260 132 320 Q146 344 128 372" fill="none" stroke="{INK}" stroke-width="22" stroke-linecap="round"/>'
                        f'<path d="M136 200 Q118 260 132 320 Q146 344 128 372" fill="none" stroke="{c["hair"]}" stroke-width="13" stroke-linecap="round"/>'
                        f'<path d="M126 250 l14 6 M128 284 l14 4 M134 318 l12 -2" stroke="{INK}" stroke-width="3"/>'
                        f'<path d="M178 228 Q200 234 220 228" fill="none" stroke="{INK}" stroke-width="0"/>'
                        f'<circle cx="170" cy="208" r="20" fill="none" stroke="{INK}" stroke-width="4"/><circle cx="232" cy="208" r="20" fill="none" stroke="{INK}" stroke-width="4"/><path d="M190 208 L212 208" stroke="{INK}" stroke-width="4"/>'),
    "tra-A": lambda c: f'<path d="M132 182 L124 132 L150 150 L156 108 L182 142 L200 98 L218 142 L244 108 L250 150 L276 132 L268 182 Q200 158 132 182 Z" fill="{INK}"/>',
    "tra-B": lambda c: (f'<path d="M134 186 Q134 140 200 136 Q266 140 266 186 Q200 166 134 186 Z" fill="{c["hair"]}" stroke="{INK}" stroke-width="6"/>'
                        f'<ellipse cx="200" cy="114" rx="24" ry="20" fill="{c["hair"]}" stroke="{INK}" stroke-width="6"/><path d="M188 132 L212 132" stroke="{c["trim"]}" stroke-width="7"/>'),
    "ris-A": lambda c: (f'<path d="M128 196 Q126 132 200 128 Q274 132 272 196 Q200 170 128 196 Z" fill="{c["trim"]}" stroke="{INK}" stroke-width="7"/>'
                        f'<path d="M262 176 Q292 172 300 196 Q284 190 270 196" fill="{c["trim"]}" stroke="{INK}" stroke-width="6"/>'
                        f'<path d="M140 176 Q200 158 260 176" fill="none" stroke="{PAPER}" stroke-width="4" stroke-dasharray="2 10" stroke-linecap="round"/>'
                        f'<path d="M232 184 L252 236" stroke="{INK}" stroke-width="5"/><path d="M236 196 l12 -4 M240 210 l12 -4 M244 224 l12 -4" stroke="{INK}" stroke-width="3"/>'),  # scar
    "ris-B": lambda c: (f'<path d="M124 206 Q120 120 200 116 Q280 120 276 206 L262 206 Q260 150 200 148 Q140 150 138 206 Z" fill="{SLATE}" stroke="{INK}" stroke-width="8"/>'
                        f'<path d="M200 116 L200 206" stroke="{INK}" stroke-width="5"/><path d="M124 206 L150 206 M250 206 L276 206" stroke="{INK}" stroke-width="8"/>'
                        f'<path d="M140 250 Q150 318 200 322 Q250 318 260 250 Q240 286 200 284 Q160 286 140 250 Z" fill="{c["hair"]}" stroke="{INK}" stroke-width="6"/>'),  # helmet + beard
}

CHARS = {
    ("navigator", "A"): dict(skin="#D8AA86", coat="#38332E", trim=CRIMSON, hat=INK, hair=INK, key="nav-A", face="sharp", bg="speed"),
    ("navigator", "B"): dict(skin="#F0CDA8", coat=NAVY, trim=PAPER, hat=NAVY, hair="#6B4A2B", key="nav-B", face="sharp", bg="sun"),
    ("trader", "A"): dict(skin="#8D5A3B", coat=CRIMSON, shirt=PAPER, trim=CRIMSON, hair=INK, key="tra-A", face="smirk", bg="speed"),
    ("trader", "B"): dict(skin="#C98D62", coat=NAVY, shirt="#DCE5E8", trim=NAVY, hair="#2B2B2B", key="tra-B", face="smirk", bg="sun"),
    ("riskmaster", "A"): dict(skin="#B97A54", coat="#38332E", trim=CRIMSON, hair=INK, key="ris-A", face="stern", bg="speed"),
    ("riskmaster", "B"): dict(skin="#E4B48E", coat="#203B50", trim=NAVY, hair="#5A3A22", key="ris-B", face="stern", bg="sun"),
}
ROLE_FN = {"navigator": navigator, "trader": trader, "riskmaster": riskmaster}


def build(role, crew, c):
    body, headwear, prop = ROLE_FN[role](c)
    face = ears(c["skin"]) + head(c["skin"]) + eyes(c["face"]) + nose() + mouth(c["face"])
    # draw order: body, head, hair/hat, then the prop in front (props sit beside or below the head, never on it)
    fig = body + face + HAIR[c["key"]](c) + headwear + prop
    bg = speedlines() if c["bg"] == "speed" else bg_sun(GOLD if crew == "B" else CRIMSON)
    bg = f'<rect x="0" y="76" width="400" height="348" fill="{PARCH}"/>{bg}<path d="M0 400 Q100 360 200 384 Q300 360 400 400 L400 430 L0 430 Z" fill="{TONE}"/>'
    return card(role, crew, fig, bg)


if __name__ == "__main__":
    for (role, crew), c in CHARS.items():
        (OUT / f"{role}-crew-{crew.lower()}.svg").write_text(build(role, crew, c))
        print("wrote", role, crew)

"""Regenerate docs/pv/medal/werewolftown-1st.svg (the award badge in the README).

Records: 「狼人镇·AI Agent」秋季校园挑战赛 by 淘天集团 / 天猫校园 / WhoisSpy.ai (competition id 21):
         Horon_harness 1st on the final leaderboard. 868 is the "Active Agents" count the
         competition page itself shows (https://whoisspy.ai/#/competitionDetail?id=21).
Does:    a frameless badge on a transparent background (laurels hug the text, like award
         badges on product sites; the colours read on GitHub's light and dark pages): the organiser's logo, "#1 of 868", the event name, and two gold
         laurel branches. The logo is the official orange 淘天集团 lockup from talent.taotian.com
         (its "| 校园招聘" suffix cropped off; taotian-logo.png here), embedded as a data URI. Text is
         converted to outlines with Instrument Serif from ../banner/fonts (SIL OFL 1.1),
         because GitHub shows README SVGs through <img>, where web fonts cannot load.
Output:  werewolftown-1st.svg next to this script.

Needs:   pip install fonttools uharfbuzz
Run:     python docs/pv/medal/build_medal.py
"""
import base64
import math
import tempfile
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
FONT_DIR = HERE.parent / "banner" / "fonts"
OUT = HERE / "werewolftown-1st.svg"

EYEBROW = "WEREWOLF TOWN AI AGENT"
TITLE = "#1 of 868"
W, H = 240, 104
LOGO = HERE / "taotian-logo.png"
LOGO_W, LOGO_H = 456, 105            # pixel size of the png


def fmt(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s != "-0" else "0"


def load_font(woff_name):
    """HarfBuzz cannot read WOFF, so unwrap it to a temporary TTF."""
    ttf = Path(tempfile.gettempdir()) / woff_name.replace(".woff", ".ttf")
    if not ttf.exists():
        f = TTFont(FONT_DIR / woff_name)
        f.flavor = None
        f.save(ttf)
    return str(ttf)


def text_path(font_file, text, size, cx, y, tracking=0.0):
    """Shape with HarfBuzz and centre the line on cx; return the svg path d."""
    font = hb.Font(hb.Face(hb.Blob.from_file_path(font_file)))
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": False})
    tt = TTFont(font_file)
    gs, order = tt.getGlyphSet(), tt.getGlyphOrder()
    k = size / tt["head"].unitsPerEm
    width = sum(p.x_advance for p in buf.glyph_positions) * k + tracking * (len(text) - 1)
    x = cx - width / 2
    cur, parts = 0.0, []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        if info.codepoint == 0:
            raise SystemExit(f"font has no glyph for a character in {text!r}")
        pen = SVGPathPen(gs, ntos=fmt)
        gs[order[info.codepoint]].draw(
            TransformPen(pen, (k, 0, 0, -k, x + (cur + pos.x_offset) * k, y - pos.y_offset * k))
        )
        parts.append(pen.getCommands())
        cur += pos.x_advance + tracking / k
    return " ".join(p for p in parts if p)


def leaf(x, y, angle, length, width):
    """A pointed leaf from (x, y) toward `angle` (radians)."""
    ca, sa = math.cos(angle), math.sin(angle)
    def p(u, v):  # u along the leaf, v across it
        return f"{fmt(x + u * ca - v * sa)} {fmt(y + u * sa + v * ca)}"
    return (f"M {p(0, 0)} Q {p(length * 0.45, -width)} {p(length, 0)} "
            f"Q {p(length * 0.45, width)} {p(0, 0)} Z")


def laurel(cx, cy, r, side):
    """One branch curving up one side of a circle; side=-1 is left, +1 is right."""
    start, end, n = 22, 168, 9            # degrees from the bottom, going up the side
    def pt(deg):
        t = math.radians(deg)
        return cx + side * r * math.sin(t), cy + r * math.cos(t)
    sx, sy = pt(start)
    ex, ey = pt(end - 8)
    stem = (f"M {fmt(sx)} {fmt(sy)} A {r} {r} 0 0 {1 if side < 0 else 0} {fmt(ex)} {fmt(ey)}")
    leaves = []
    for i in range(n):
        deg = start + 6 + (end - start - 14) * i / (n - 1)
        x, y = pt(deg)
        t = math.radians(deg)
        # tangent pointing up the branch
        tx, ty = side * math.cos(t), -math.sin(t)
        tang = math.atan2(ty, tx)
        size = 1 - 0.35 * i / (n - 1)
        for spread, s in ((0.62, side), (-0.62, side)):
            leaves.append(leaf(x, y, tang + spread * -s, 12 * size, 3.7 * size))
    tx_, ty_ = pt(end - 8)
    t = math.radians(end - 8)
    leaves.append(leaf(tx_, ty_, math.atan2(-math.sin(t), side * math.cos(t)), 10, 3.2))
    return stem, " ".join(leaves)


reg = load_font("instrument-serif-latin-400-normal.woff")
ita = load_font("instrument-serif-latin-400-italic.woff")

title_d = text_path(ita, TITLE.replace(" ", "\u2004"), 32, W / 2, 72)   # a wider space: "1 of" reads as "1of" in the italic
eyebrow_d = text_path(reg, EYEBROW, 11.5, W / 2, 91, tracking=1.4)
lh = 25
lw = lh * LOGO_W / LOGO_H
logo_b64 = base64.b64encode(LOGO.read_bytes()).decode()

ls, ll = laurel(40, 53, 36, -1)
rs, rl = laurel(W - 40, 53, 36, +1)

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">
  <title id="t">#1 of 868, Werewolf Town AI Agent Challenge by Taobao &amp; Tmall Group</title>
  <desc id="d">Horon_harness finished first of 868 agents in the Werewolf Town AI Agent campus challenge run by Taobao &amp; Tmall Group, Tmall Campus and WhoisSpy.ai, November 2026.</desc>
  <defs>
    <linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#F59E0B"/>
      <stop offset=".6" stop-color="#D97706"/>
      <stop offset="1" stop-color="#B45309"/>
    </linearGradient>
  </defs>
  <g fill="none" stroke="url(#gold)" stroke-width="1.3" stroke-linecap="round">
    <path d="{ls}"/><path d="{rs}"/>
  </g>
  <g fill="url(#gold)">
    <path d="{ll}"/><path d="{rl}"/>
  </g>
  <image x="{fmt(W / 2 - lw / 2)}" y="11" width="{fmt(lw)}" height="{lh}" href="data:image/png;base64,{logo_b64}"/>
  <path d="{eyebrow_d}" fill="#6E7781"/>
  <path d="{title_d}" fill="url(#gold)"/>
</svg>
'''

OUT.write_text(svg, encoding="utf-8", newline="\n")
print(f"wrote {OUT} ({len(svg)} bytes); {W} x {H}")

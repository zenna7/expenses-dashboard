"""Draw the Erasmus Expenses app icon (1024 px) and export PNG + ICNS.

    pip install cairocffi pillow
    python scripts/make_icon.py icons/erasmus-expenses.png icons/erasmus-expenses.icns
"""
import math
import sys
import cairocffi as cairo
from PIL import Image

S = 1024
out_png, out_icns = sys.argv[1], sys.argv[2]
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, S, S)
c = cairo.Context(surf)

def rrect(x, y, w, h, r):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    c.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    c.close_path()

def hexrgb(h, a=1.0):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (a,)

# macOS icon grid: 824 px tile centred, soft shadow below
X, Y, W, R = 100, 92, 824, 185
for i, a in enumerate([0.05, 0.04, 0.03, 0.02]):
    rrect(X - 2 - i * 3, Y + 14 + i * 4, W + 4 + i * 6, W + 4 + i * 4, R + i * 3)
    c.set_source_rgba(0, 0, 0, a); c.fill()

rrect(X, Y, W, W, R)
g = cairo.LinearGradient(0, Y, 0, Y + W)
g.add_color_stop_rgba(0, *hexrgb("#4a9af2"))
g.add_color_stop_rgba(1, *hexrgb("#1652a3"))
c.set_source(g); c.fill_preserve()
c.save(); c.clip()

# subtle top highlight
hl = cairo.LinearGradient(0, Y, 0, Y + W * 0.5)
hl.add_color_stop_rgba(0, 1, 1, 1, 0.14); hl.add_color_stop_rgba(1, 1, 1, 1, 0)
c.rectangle(X, Y, W, W * 0.5); c.set_source(hl); c.fill()

# bar chart (white, rounded tops), baseline near the bottom
base = Y + W - 170
bars = [(250, 190), (370, 300), (490, 230), (610, 360)]
for bx, h in bars:
    rrect(bx, base - h, 92, h + 40, 26)
    c.set_source_rgba(1, 1, 1, 0.92); c.fill()
c.restore()

# dotted flight path arcing up to the coin, with a small plane
c.set_line_width(14); c.set_line_cap(cairo.LINE_CAP_ROUND)
c.set_dash([1, 34])
c.move_to(205, 430)
c.curve_to(300, 230, 470, 175, 600, 240)
c.set_source_rgba(1, 1, 1, 0.85); c.stroke()
c.set_dash([])

def plane(x, y, ang, s):
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(s, s)
    c.move_to(30, 0)                         # nose
    c.line_to(-6, -7); c.line_to(-14, -32); c.line_to(-24, -32); c.line_to(-18, -7)
    c.line_to(-32, -6); c.line_to(-38, -16); c.line_to(-44, -16); c.line_to(-40, 0)
    c.line_to(-44, 16); c.line_to(-38, 16); c.line_to(-32, 6); c.line_to(-18, 7)
    c.line_to(-24, 32); c.line_to(-14, 32); c.line_to(-6, 7); c.close_path()
    c.set_source_rgba(1, 1, 1, 1); c.fill(); c.restore()
plane(212, 408, -1.15, 1.55)

# € coin top-right, with a soft shadow
cx, cy, r = 700, 330, 150
c.arc(cx + 6, cy + 14, r, 0, 2 * math.pi); c.set_source_rgba(0, 0, 0, 0.18); c.fill()
c.arc(cx, cy, r, 0, 2 * math.pi)
cg = cairo.LinearGradient(0, cy - r, 0, cy + r)
cg.add_color_stop_rgba(0, *hexrgb("#ffd36b")); cg.add_color_stop_rgba(1, *hexrgb("#f2a600"))
c.set_source(cg); c.fill()
c.arc(cx, cy, r - 18, 0, 2 * math.pi)
c.set_source_rgba(1, 1, 1, 0.35); c.set_line_width(8); c.stroke()

c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
c.set_font_size(205)
xb, yb, tw, th, _, _ = c.text_extents("€")
c.move_to(cx - tw / 2 - xb, cy - th / 2 - yb)
c.set_source_rgba(*hexrgb("#8a5a00")); c.show_text("€")

surf.write_to_png(out_png)

img = Image.open(out_png).convert("RGBA")
img.save(out_icns, format="ICNS",
         sizes=[(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512), (1024, 1024)])
print("ok")

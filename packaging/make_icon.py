"""Draws the app icon: input nodes wired to a result node."""
import sys

from PIL import Image, ImageDraw

S = 1024
img = Image.new("RGBA", (S, S))
d = ImageDraw.Draw(img)
d.rounded_rectangle((32, 32, S - 32, S - 32), 200, fill="#1b1b1f")
for y in (330, 694):
    d.line((330, y, 700, 512), fill="#f2b84b", width=44)
for y in (330, 694):
    d.rounded_rectangle((170, y - 110, 390, y + 110), 48, fill="#f2b84b")
d.rounded_rectangle((570, 372, 850, 652), 60, fill="#4bb38a")
img.resize((256, 256), Image.Resampling.LANCZOS).save(
    sys.argv[1], sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])

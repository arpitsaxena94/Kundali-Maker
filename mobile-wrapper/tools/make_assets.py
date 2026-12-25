from PIL import Image, ImageDraw
from pathlib import Path

OUT = Path("resources")
OUT.mkdir(exist_ok=True)
S = 1024
NAVY = (16, 24, 63, 255)
GOLD = (232, 193, 93, 255)
PALE = (255, 238, 177, 255)

def draw_yantra(image):
    d = ImageDraw.Draw(image)
    cx = cy = 512
    def circle(r, color, width):
        d.ellipse((cx-r, cy-r, cx+r, cy+r), outline=color, width=width)
    def line(points, width):
        d.line(points, fill=GOLD, width=width, joint="curve")
    circle(360, GOLD, 18)
    circle(320, (214, 180, 95, 210), 5)
    line([(512,170),(854,512),(512,854),(170,512),(512,170)], 12)
    line([(512,170),(512,854)], 10)
    line([(170,512),(854,512)], 10)
    line([(270,270),(754,754)], 8)
    line([(754,270),(270,754)], 8)
    line([(512,170),(612,412),(854,512),(612,612),(512,854),(412,612),(170,512),(412,412),(512,170)], 8)
    circle(112, GOLD, 14)
    line([(512,430),(594,512),(512,594),(430,512),(512,430)], 12)
    d.ellipse((484,484,540,540), fill=PALE)
    for x, y in [(512,116),(908,512),(512,908),(116,512)]:
        d.ellipse((x-13,y-13,x+13,y+13), fill=PALE)

# Standard 1024px launcher source required by @capacitor/assets.
icon = Image.new("RGBA", (S, S), NAVY)
px = icon.load()
for y in range(S):
    for x in range(S):
        t = (x + y) / (2 * S)
        px[x, y] = (int(16 + 24*t), int(24 + 36*t), int(63 + 58*t), 255)
draw_yantra(icon)
icon.save(OUT / "icon.png")
icon.save(OUT / "icon-only.png")

# Adaptive icon layers: transparent foreground and solid background.
foreground = Image.new("RGBA", (S, S), (0, 0, 0, 0))
draw_yantra(foreground)
foreground.save(OUT / "icon-foreground.png")
Image.new("RGBA", (S, S), NAVY).save(OUT / "icon-background.png")

splash = Image.new("RGB", (2732, 2732), (16, 24, 63))
small = icon.resize((900, 900), Image.Resampling.LANCZOS)
splash.paste(small, (916, 916), small)
splash.save(OUT / "splash.png")

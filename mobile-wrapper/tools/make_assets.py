from PIL import Image, ImageDraw
from pathlib import Path
import math

OUT = Path("resources")
OUT.mkdir(exist_ok=True)
S = 1024
im = Image.new("RGBA", (S, S), (16, 24, 63, 255))
px = im.load()
for y in range(S):
    for x in range(S):
        t = (x + y) / (2 * S)
        px[x, y] = (int(16 + 24*t), int(24 + 36*t), int(63 + 58*t), 255)
d = ImageDraw.Draw(im)
gold = (232, 193, 93, 255)
pale = (255, 238, 177, 255)
cx = cy = 512
def circle(r, fill=None, width=1):
    d.ellipse((cx-r, cy-r, cx+r, cy+r), outline=fill, width=width)
circle(360, gold, 18); circle(320, (214,180,95,210), 5)
def line(points, fill=gold, width=12):
    d.line(points, fill=fill, width=width, joint="curve")
diamond = [(512,170),(854,512),(512,854),(170,512),(512,170)]
line(diamond)
line([(512,170),(512,854)], width=10)
line([(170,512),(854,512)], width=10)
line([(270,270),(754,754)], width=8)
line([(754,270),(270,754)], width=8)
line([(512,170),(612,412),(854,512),(612,612),(512,854),(412,612),(170,512),(412,412),(512,170)], width=8)
circle(112, gold, 14)
line([(512,430),(594,512),(512,594),(430,512),(512,430)], width=12)
d.ellipse((484,484,540,540), fill=pale)
for x,y in [(512,116),(908,512),(512,908),(116,512)]:
    d.ellipse((x-13,y-13,x+13,y+13), fill=pale)
im.save(OUT/"icon-only.png")
splash = Image.new("RGB",(2732,2732),(16,24,63))
small = im.resize((900,900), Image.Resampling.LANCZOS)
splash.paste(small,(916,916),small)
splash.save(OUT/"splash.png")

"""Compose the RGBA end-title overlay (1920x1080) for the Slifer storm cinematic."""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
title = "欧西里斯的天空龙"
subtitle = "OSIRIS THE SKY DRAGON"

f_title = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 92)
f_sub = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 27)

# measure title
tmp = ImageDraw.Draw(out)
tb = tmp.textbbox((0, 0), title, font=f_title)
tw, th = tb[2] - tb[0], tb[3] - tb[1]
tx = (W - tw) // 2 - tb[0]
ty = 842 - tb[1]

# glow layer (blue)
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.text((tx, ty), title, font=f_title, fill=(70, 130, 255, 235))
glow = glow.filter(ImageFilter.GaussianBlur(18))
out = Image.alpha_composite(out, glow)

# dark soft shadow for readability
shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
sd = ImageDraw.Draw(shadow)
sd.text((tx + 3, ty + 4), title, font=f_title, fill=(0, 0, 0, 220))
shadow = shadow.filter(ImageFilter.GaussianBlur(6))
out = Image.alpha_composite(out, shadow)

# title gradient fill (white top -> pale ice blue bottom)
mask = Image.new("L", (W, H), 0)
md = ImageDraw.Draw(mask)
md.text((tx, ty), title, font=f_title, fill=255)
grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gp = grad.load()
y0, y1 = ty + tb[1], ty + tb[3]
for y in range(max(0, y0 - 5), min(H, y1 + 5)):
    k = (y - y0) / max(1, (y1 - y0))
    r = int(255 - 32 * k)
    g = int(252 - 14 * k)
    b = int(238 + 8 * k)
    for x in range(max(0, tx - 5), min(W, tx + tw + 10)):
        pass
# simpler: solid gradient via numpy on bbox
import numpy as np
garr = np.zeros((H, W, 4), dtype=np.uint8)
ys = np.arange(y0, y1 + 1)
k = (ys - y0) / max(1, (y1 - y0))
garr[y0:y1 + 1, :, 0] = np.clip(255 - 32 * k, 0, 255).astype(np.uint8)[:, None]
garr[y0:y1 + 1, :, 1] = np.clip(252 - 14 * k, 0, 255).astype(np.uint8)[:, None]
garr[y0:y1 + 1, :, 2] = np.clip(238 + 10 * k, 0, 255).astype(np.uint8)[:, None]
garr[:, :, 3] = np.array(mask)
out = Image.alpha_composite(out, Image.fromarray(garr, "RGBA"))

# subtitle letter-spaced
dr = ImageDraw.Draw(out)
spacing = 13
sb_list = list(subtitle)
widths = [dr.textlength(c, font=f_sub) for c in sb_list]
total = sum(widths) + spacing * (len(sb_list) - 1)
sx = (W - total) / 2
sy = 972
for c, cw in zip(sb_list, widths):
    dr.text((sx + 1, sy + 2), c, font=f_sub, fill=(0, 0, 0, 180))
    dr.text((sx, sy), c, font=f_sub, fill=(178, 208, 255, 235))
    sx += cw + spacing

# thin ornamental lines flanking the subtitle (outside the text span)
line_y = sy + 18
dr.line([(W / 2 - total / 2 - 230, line_y), (W / 2 - total / 2 - 45, line_y)], fill=(150, 190, 255, 150), width=2)
dr.line([(W / 2 + total / 2 + 45, line_y), (W / 2 + total / 2 + 230, line_y)], fill=(150, 190, 255, 150), width=2)

out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "title_overlay.png")
out.save(out_path)
print("TITLE_WRITTEN", out_path, out.size)
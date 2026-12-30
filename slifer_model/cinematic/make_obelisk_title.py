"""Title overlay for the Obelisk cinematic (1920x1080 RGBA PNG)."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
OUT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model\cinematic\obelisk\title_overlay.png"
MAIN = "欧贝利斯克的巨神兵"
SUB = "O B E L I S K   T H E   T O R M E N T O R"
FONT_MAIN = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_SUB = r"C:\Windows\Fonts\msyh.ttc"

main_font = ImageFont.truetype(FONT_MAIN, 92)
sub_font = ImageFont.truetype(FONT_SUB, 27)

img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
dummy = ImageDraw.Draw(img)

def center_text(draw, text, font, y_top, fill, cx=W // 2, stroke=0):
    bb = draw.textbbox((0, 0), text, font=font)
    w = bb[2] - bb[0]
    x = cx - w // 2 - bb[0]
    y = y_top - bb[1]
    draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke, stroke_fill=fill)
    return x, y, w, bb[3] - bb[1]

# ---- main title metrics
mb = dummy.textbbox((0, 0), MAIN, font=main_font)
mw, mh = mb[2] - mb[0], mb[3] - mb[1]
main_top = 838

# shadow layer
shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
sd = ImageDraw.Draw(shadow)
center_text(sd, MAIN, main_font, main_top + 6, (0, 0, 0, 235), stroke=2)
shadow = shadow.filter(ImageFilter.GaussianBlur(7))
img.alpha_composite(shadow)

# outer blue glow
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
center_text(gd, MAIN, main_font, main_top, (64, 122, 255, 220))
glow = glow.filter(ImageFilter.GaussianBlur(22))
img.alpha_composite(glow)
glow2 = glow.filter(ImageFilter.GaussianBlur(8))
img.alpha_composite(glow2)

# gradient-filled crisp text
mask = Image.new("L", (W, H), 0)
md = ImageDraw.Draw(mask)
center_text(md, MAIN, main_font, main_top, 255)
grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gpix = grad.load()
# vertical gradient across the main title box
y0, y1 = main_top - 6, main_top + mh + 10
top_col = (238, 246, 255)
bot_col = (128, 178, 255)
for y in range(max(0, y0), min(H, y1)):
    k = (y - y0) / max(1, (y1 - y0))
    r = int(top_col[0] + (bot_col[0] - top_col[0]) * k)
    g = int(top_col[1] + (bot_col[1] - top_col[1]) * k)
    b = int(top_col[2] + (bot_col[2] - top_col[2]) * k)
    for x in range(W):
        gpix[x, y] = (r, g, b, 255)
text_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
text_img.paste(grad, (0, 0), mask)
img.alpha_composite(text_img)

# ---- subtitle
sub_top = 968
sb = dummy.textbbox((0, 0), SUB, font=sub_font)
sw, sh = sb[2] - sb[0], sb[3] - sb[1]
sub_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
sgd = ImageDraw.Draw(sub_glow)
center_text(sgd, SUB, sub_font, sub_top, (70, 130, 255, 150))
sub_glow = sub_glow.filter(ImageFilter.GaussianBlur(6))
img.alpha_composite(sub_glow)
d = ImageDraw.Draw(img)
center_text(d, SUB, sub_font, sub_top, (186, 214, 255, 255))
# side decorative lines, outside the subtitle
line_y = sub_top + sh // 2 + 1
half = sw // 2
for x0, x1 in [(W // 2 - half - 44, W // 2 - half - 225), (W // 2 + half + 44, W // 2 + half + 225)]:
    d.line([(x0, line_y), (x1, line_y)], fill=(126, 172, 255, 190), width=2)
    xs = x1 if x1 > x0 else x0
    d.ellipse([xs - 4, line_y - 4, xs + 4, line_y + 4], fill=(160, 200, 255, 230))

img.save(OUT)
print("SAVED", OUT, "main_w", mw, "sub_w", sw)
"""
生成中文版「奥西里斯之天空龙」卡图（200x290）与缩略图（50x72），并把卡图列表指向它。
- 底图：原版三幻神共用的红色幻神边框（取三张原版神卡逐像素中位数去掉英文文字）
- 名称栏与说明区重新绘制中文
- list_card.txt 第951项(天空龙槽位) -> D309.bmp；第1110项(无限的手札) -> 9305.bmp
"""
import os, shutil, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
AB = os.path.join(ROOT, "Aboriginal  Version", "Data")
GAMES = ["Joey the Passion", "Yugi the Destiny"]
FONT_NAME = ImageFont.truetype(r"C:\Windows\Fonts\simhei.ttf", 14)
FONT_DESC = ImageFont.truetype(r"C:\Windows\Fonts\simsun.ttc", 9)
INK = (58, 14, 6)

NAME_BOX = (12, 16, 188, 38)       # 名称栏内部
DESC_BOX = (8, 208, 194, 290)     # 说明区
DESC_LINES = [
    "【幻神兽族／效果】",
    "这张卡的召唤需要3只祭品。",
    "这张卡不能成为魔法·陷阱卡的对象。",
    "①：攻击力·守备力变成自己手卡",
    "数量×１０００的数值。",
    "②：对方召唤怪兽成功时，那只",
    "攻击表示怪兽攻击力下降２０００，",
    "攻击力变成０的场合破坏。",
]

def base_frame():
    ims = [np.asarray(Image.open(os.path.join(AB, "card", f"{n}.bmp")).convert("RGB")) for n in ("7607", "7707", "7807")]
    return np.median(np.stack(ims), axis=0).astype(np.uint8)

def fill_region(arr, box, color):
    x0, y0, x1, y1 = box
    arr[y0:y1, x0:x1] = color

def make_card():
    src = Image.open(os.path.join(AB, "card", "7707.bmp")).convert("RGB")
    # 说明区：用大半径模糊把英文文字抹成背景纹理
    blurred = src.crop(DESC_BOX).filter(ImageFilter.GaussianBlur(5))
    im = src.copy(); im.paste(blurred, DESC_BOX)
    arr = np.array(im)
    # 名称栏底色：取名称栏内不含文字的亮色中位数
    reg = arr[NAME_BOX[1]:NAME_BOX[3], NAME_BOX[0]:NAME_BOX[2]].reshape(-1, 3)
    bright = reg[reg.sum(1) > 330]
    fill_region(arr, NAME_BOX, np.median(bright, axis=0))
    im = Image.fromarray(arr)
    d = ImageDraw.Draw(im)
    name = "奥西里斯之天空龙"
    w = d.textlength(name, font=FONT_NAME)
    d.text((93 - w / 2, 18), name, font=FONT_NAME, fill=INK)
    # 右上角「神」属性徽章：金色圆环 + 铜金色圆底 + 白字（按用户给的参考样式）
    R = 12; cx, cy = 170, 27
    d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=(236, 196, 92), outline=(150, 108, 30))
    d.ellipse((cx - R + 2, cy - R + 2, cx + R - 2, cy + R - 2), fill=(166, 116, 34))
    d.ellipse((cx - R + 4, cy - R + 4, cx + R - 5, cy + R - 5), fill=(190, 138, 44))
    bw = d.textlength("神", font=FONT_NAME)
    d.text((cx - bw / 2, cy - 7), "神", font=FONT_NAME, fill=(240, 240, 240))
    y = 208
    for line in DESC_LINES:
        d.text((10, y), line, font=FONT_DESC, fill=INK)
        y += 10
    return im

def fix_lists(game):
    for sub in ("card", "mini"):
        p = os.path.join(game, "Data", sub, "list_card.txt")
        if not os.path.exists(p + ".bak"): shutil.copy2(p, p + ".bak")
        t = open(p, encoding="utf-8", newline="").read()
        # 951: 天空龙 -> D309.bmp（不覆盖第1108项巨神兵的 D310.bmp）
        t = re.sub(r"(//[ \t]*0951:\[[0-9A-Fa-f]+\][ \t]*\r?\n)[^\r\n]+", lambda m: m.group(1) + "D309.bmp", t)
        t = re.sub(r"(//[ \t]*1110:\[1912\][ \t]*\r?\n)7807\.bmp", lambda m: m.group(1) + "9305.bmp", t)
        open(p, "w", encoding="utf-8", newline="").write(t)
        print("  列表已更新:", sub)

if __name__ == "__main__":
    card = make_card()
    mini = card.resize((50, 72), Image.LANCZOS)
    for g in GAMES:
        game = os.path.join(ROOT, g)
        print("==", g)
        card.save(os.path.join(game, "Data", "card", "D309.bmp"))
        mini.save(os.path.join(game, "Data", "mini", "D309.bmp"))
        fix_lists(game)
    card.resize((600, 870), Image.LANCZOS).save(os.path.join(ROOT, "slifer_preview.png"))
    print("完成")

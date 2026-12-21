"""
欧贝利斯克的巨神兵：做成可进卡组的怪兽卡（固定 攻4000/守3000，无引擎效果）
- 槽 1108（原「决斗前线」广告卡，ID 1910 保留，intid[1910]=1108 不变）
- prop：神属性(7) 10星 龙族 效果标记 攻4000 守3000；pack=7（可入卡组）
- 卡图：原版 7607.bmp 蓝色巨神兵边框，重绘中文名称/说明，右上角金色「神」徽章 -> D310.bmp
- list_card.txt 第1108项 -> D310.bmp
"""
import os, re, struct, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
AB = os.path.join(ROOT, "Aboriginal  Version", "Data")
GAMES = ["Joey the Passion", "Yugi the Destiny"]
SLOT, CARD_ID, IMG = 1108, 1910, "D310.bmp"
FONT_NAME = ImageFont.truetype(r"C:\Windows\Fonts\simhei.ttf", 14)
FONT_DESC = ImageFont.truetype(r"C:\Windows\Fonts\simsun.ttc", 9)
INK = (58, 14, 6)
NAME = "欧贝利斯克的巨神兵"
DESC = ("这张卡需要3只祭品（等级10）。这张卡不能成为魔法·陷阱卡的对象。这张卡不能特殊召唤。"
        "召唤成功时，对方不能发动魔法·陷阱卡。"
        "此外，自己主要阶段点击场上的这张卡可以发动：解放这张卡以外的自己场上2只怪兽，破坏对方场上全部怪兽（灵魂能量MAX）。")
DESC_LINES = [
    "【幻神兽族／效果】",
    "这张卡的召唤需要３只祭品。",
    "这张卡不能成为魔法·陷阱卡的对象。",
    "这张卡不能特殊召唤。召唤成功时",
    "对方不能发动魔法·陷阱卡。",
    "场上点击此卡发动：解放这张卡",
    "以外的自己２只怪兽，破坏对方场上",
    "全部怪兽（灵魂能量ＭＡＸ）。",
]
NAME_BOX = (12, 16, 188, 38)
DESC_BOX = (8, 208, 194, 290)

def set_text(b, i, w, s):
    raw = s.encode('gbk'); assert len(raw) < w, len(raw)
    b[i * w:(i + 1) * w] = raw + b'\x00' * (w - len(raw))

def patch_data(game):
    bindir = os.path.join(game, "Data", "bin#")
    rd = lambda n: bytearray(open(os.path.join(bindir, n), 'rb').read())
    idb, prop, name, desc, pack = (rd(n) for n in
        ["card_id.bin", "card_prop.bin", "card_namejpn.bin", "card_descjpn.bin", "card_pack.bin"])
    cur_prop = struct.unpack_from('<I', prop, SLOT * 4)[0]
    if struct.unpack_from('<H', pack, SLOT * 2)[0] == 7 and cur_prop >> 25 == 10:
        set_text(name, SLOT, 64, NAME)
        set_text(desc, SLOT, 512, DESC)
        open(os.path.join(bindir, "card_namejpn.bin"), 'wb').write(name)
        open(os.path.join(bindir, "card_descjpn.bin"), 'wb').write(desc)
        print("  数据已是巨神兵，已更新卡名/说明"); return
    assert struct.unpack_from('<H', idb, SLOT * 2)[0] == CARD_ID, "1108 不是原巨神兵ID"
    p = (7 << 29) | (10 << 25) | (5 << 20) | (1 << 18) | (400 << 9) | 400
    struct.pack_into('<I', prop, SLOT * 4, p)
    struct.pack_into('<H', pack, SLOT * 2, 7)
    set_text(name, SLOT, 64, NAME)
    set_text(desc, SLOT, 512, DESC)
    for n, b in [("card_prop.bin", prop), ("card_pack.bin", pack),
                 ("card_namejpn.bin", name), ("card_descjpn.bin", desc)]:
        open(os.path.join(bindir, n), 'wb').write(b)
    print("  数据已写入")

def make_card():
    src = Image.open(os.path.join(AB, "card", "7607.bmp")).convert("RGB")
    im = src.copy()
    im.paste(src.crop(DESC_BOX).filter(ImageFilter.GaussianBlur(5)), DESC_BOX)
    arr = np.array(im)
    reg = arr[NAME_BOX[1]:NAME_BOX[3], NAME_BOX[0]:NAME_BOX[2]].reshape(-1, 3)
    bright = reg[reg.sum(1) > 330]
    arr[NAME_BOX[1]:NAME_BOX[3], NAME_BOX[0]:NAME_BOX[2]] = np.median(bright, axis=0)
    im = Image.fromarray(arr)
    d = ImageDraw.Draw(im)
    w = d.textlength(NAME, font=FONT_NAME)
    d.text((93 - w / 2, 18), NAME, font=FONT_NAME, fill=INK)
    R = 12; cx, cy = 170, 27
    d.ellipse((cx - R, cy - R, cx + R, cy + R), fill=(236, 196, 92), outline=(150, 108, 30))
    d.ellipse((cx - R + 2, cy - R + 2, cx + R - 2, cy + R - 2), fill=(166, 116, 34))
    d.ellipse((cx - R + 4, cy - R + 4, cx + R - 5, cy + R - 5), fill=(190, 138, 44))
    bw = d.textlength("神", font=FONT_NAME)
    d.text((cx - bw / 2, cy - 7), "神", font=FONT_NAME, fill=(240, 240, 240))
    y = 208
    for line in DESC_LINES:
        d.text((10, y), line, font=FONT_DESC, fill=INK); y += 10
    return im

def fix_list(game):
    for sub in ("card", "mini"):
        p = os.path.join(game, "Data", sub, "list_card.txt")
        if not os.path.exists(p + ".bak"): shutil.copy2(p, p + ".bak")
        t = open(p, encoding="utf-8", newline="").read()
        t = re.sub(r"(//[ \t]*1108:\[[0-9A-Fa-f]+\][ \t]*\r?\n)[^\r\n]+", lambda m: m.group(1) + IMG, t)
        open(p, "w", encoding="utf-8", newline="").write(t)
    print("  列表已更新")

if __name__ == "__main__":
    card = make_card()
    mini = card.resize((50, 72), Image.LANCZOS)
    for g in GAMES:
        game = os.path.join(ROOT, g); print("==", g)
        patch_data(game)
        card.save(os.path.join(game, "Data", "card", IMG))
        mini.save(os.path.join(game, "Data", "mini", IMG))
        fix_list(game)
    card.resize((600, 870), Image.LANCZOS).save(os.path.join(ROOT, "obelisk_preview.png"))
    print("完成")

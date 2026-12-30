"""
创建第三张神之卡「太阳神的翼神龙」（原作版）
- 恢复原版翼神龙槽位 1110，卡号 0x778(1912)，神属性/幻神兽族/10星/底层攻0/守0（通常召唤由补丁动态计算祭品合计）
- 原槽 1110 的「无限的手札」(0x593) 移到原天空龙/现活动卡槽 1109，避免丢卡
- 原版 7807.bmp 红色翼神龙边框，重绘中文名称/说明 + 右上角金色「神」徽章 -> D311.bmp
- list_card.txt 第 1110 项 -> D311.bmp；第 1109 项 -> 9305.bmp
"""
import os, re, struct, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
AB = os.path.join(ROOT, "Aboriginal  Version", "Data")
GAMES = ["Joey the Passion", "Yugi the Destiny"]
SLOT, CARD_ID, IMG = 1110, 0x778, "D311.bmp"
INFINITE_SLOT = 1109
FONT_NAME = ImageFont.truetype(r"C:\Windows\Fonts\simhei.ttf", 14)
FONT_DESC = ImageFont.truetype(r"C:\Windows\Fonts\simsun.ttc", 8)
INK = (58, 14, 6)
NAME = "太阳神的翼神龙"
DESC = ("这张卡需要3只祭品（等级10）。这张卡不能成为魔法·陷阱卡的对象。"
        "通常召唤成功时，攻击力·守备力变成解放的3只怪兽原本攻击力·守备力的合计数值。"
        "特殊召唤成功时，自己的基本分支付到只剩1点，这张卡的攻击力·守备力上升支付的数值。"
        "此外，1回合1次，自己主要阶段点击场上的这张卡并支付1000基本分，选择对方场上1只怪兽破坏（神之火焰）。")
DESC_LINES = [
    "【幻神兽族／效果】",
    "这张卡需要３只祭品（等级１０）。",
    "这张卡不能成为魔法·陷阱卡的对象。",
    "通常召唤成功时，攻守变成解放的３只",
    "怪兽原本攻击力·守备力的合计数值。",
    "特殊召唤成功时，基本分支付到只剩",
    "１点，攻守上升支付的数值。",
    "１回合１次主要阶段点击此卡并支付",
    "１０００基本分：破坏对方１只怪兽。",
]
NAME_BOX = (12, 16, 188, 38)
DESC_BOX = (8, 208, 194, 290)

def set_text(b, i, w, s):
    raw = s.encode('gbk'); assert len(raw) < w, len(raw)
    b[i * w:(i + 1) * w] = raw + b'\x00' * (w - len(raw))

def make_card():
    src = Image.open(os.path.join(AB, "card", "7807.bmp")).convert("RGB")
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
    y = 212
    for line in DESC_LINES:
        d.text((10, y), line, font=FONT_DESC, fill=INK); y += 8
    return im

def patch_data(game):
    bindir = os.path.join(game, "Data", "bin#")
    rd = lambda n: bytearray(open(os.path.join(bindir, n), 'rb').read())
    idb, prop, name, desc, pack = (rd(n) for n in
        ["card_id.bin", "card_prop.bin", "card_namejpn.bin", "card_descjpn.bin", "card_pack.bin"])
    # 如果 1109 还是旧活动卡而 1110 还是无限的手札，则把无限的手札搬到 1109
    cur_id_1110 = struct.unpack_from('<H', idb, SLOT * 2)[0]
    if cur_id_1110 == 0x593 and struct.unpack_from('<H', idb, INFINITE_SLOT * 2)[0] != 0x593:
        for arr, w in [(idb, 2), (prop, 4), (pack, 2)]:
            src = SLOT * w
            arr[INFINITE_SLOT * w:INFINITE_SLOT * w + w] = arr[src:src + w]
        for arr, w in [(name, 64), (desc, 512)]:
            arr[INFINITE_SLOT * w:(INFINITE_SLOT + 1) * w] = arr[SLOT * w:(SLOT + 1) * w]
        print("  无限的手札已从 1110 移到 1109")
    # 写入翼神龙
    struct.pack_into('<H', idb, SLOT * 2, CARD_ID)
    p = (7 << 29) | (10 << 25) | (5 << 20) | (1 << 18)  # 底层攻/守=0，模仿原本攻击力时复制0
    struct.pack_into('<I', prop, SLOT * 4, p)
    struct.pack_into('<H', pack, SLOT * 2, 7)
    set_text(name, SLOT, 64, NAME)
    set_text(desc, SLOT, 512, DESC)
    for n, b in [("card_id.bin", idb), ("card_prop.bin", prop), ("card_pack.bin", pack),
                 ("card_namejpn.bin", name), ("card_descjpn.bin", desc)]:
        open(os.path.join(bindir, n), 'wb').write(b)
    print("  数据已写入")

def fix_list(game):
    for sub in ("card", "mini"):
        p = os.path.join(game, "Data", sub, "list_card.txt")
        if not os.path.exists(p + ".bak"): shutil.copy2(p, p + ".bak")
        t = open(p, encoding="utf-8", newline="").read()
        t = re.sub(r"(//[ \t]*1110:\[[0-9A-Fa-f]+\][ \t]*\r?\n)[^\r\n]+", lambda m: m.group(1) + IMG, t)
        t = re.sub(r"(//[ \t]*1109:\[[0-9A-Fa-f]+\][ \t]*\r?\n)[^\r\n]+", lambda m: m.group(1) + "9305.bmp", t)
        open(p, "w", encoding="utf-8", newline="").write(t)
        print("  列表已更新:", sub)

if __name__ == "__main__":
    card = make_card()
    mini = card.resize((50, 72), Image.LANCZOS)
    for g in GAMES:
        game = os.path.join(ROOT, g); print("==", g)
        patch_data(game)
        card.save(os.path.join(game, "Data", "card", IMG))
        mini.save(os.path.join(game, "Data", "mini", IMG))
        fix_list(game)
    card.resize((600, 870), Image.LANCZOS).save(os.path.join(ROOT, "ra_preview.png"))
    print("完成")
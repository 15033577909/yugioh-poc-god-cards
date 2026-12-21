"""把天空龙(槽951)/巨神兵(槽1108)的说明文字改为与原作一致、不引起误解的写法"""
import os
ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
DESCS = {
    951: "这张卡需要3只祭品。这张卡不能成为魔法·陷阱卡的对象。"
         "攻击力·守备力变成自己手卡数量×１０００的数值。"
         "对方召唤·特殊召唤怪兽成功时，那只攻击表示的怪兽攻击力下降２０００，"
         "攻击力因此变成０的场合破坏（召雷弹）。",
    1108: "这张卡需要3只祭品。这张卡不能成为魔法·陷阱卡的对象。"
          "这张卡不能特殊召唤。召唤成功时，对方不能发动魔法·陷阱卡。"
          "此外，可以解放自己场上除这张卡外的2只怪兽，破坏对方场上全部怪兽（灵魂能量MAX）。",
}
def set_text(b, i, w, s):
    raw = s.encode('gbk'); assert len(raw) < w, len(raw)
    b[i * w:(i + 1) * w] = raw + b'\x00' * (w - len(raw))
for g in ("Joey the Passion", "Yugi the Destiny"):
    p = os.path.join(ROOT, g, "Data", "bin#", "card_descjpn.bin")
    b = bytearray(open(p, 'rb').read())
    for slot, s in DESCS.items(): set_text(b, slot, 512, s)
    open(p, 'wb').write(b)
    print(g, "说明已更新")

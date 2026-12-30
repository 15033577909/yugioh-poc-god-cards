"""把玩家卡组 20th Save File/tiankonglong.ydc 转成 CPU 9 星卡组 CPU_9003.ydc。
CPU 难度加强版（40 张主卡组）：
- 去掉 AI 用不好/卡手/和自家陷阱冲突的卡：
  1205 手札对换、1512 幻想召唤师（额外卡组为空）、751 人造人-念力震慑者（会封自己陷阱）、
  1033 王宫的通告（会封自己陷阱）、1063 守墓的使魔、729 暗眼幻想师、1116 暗黑使魔、
  1250 疾风之暗黑骑士 盖亚、1107 光之追放者（会卡自己死苏/过早/活死人）、1221 手札抹杀
- 去掉会清掉自己神卡的 AOE：335 黑洞、1061 大风暴、1425 激流葬
- 补进官方 9 星电脑卡组验证过 AI 会用的强力卡：
  968 天使的施舍、1079 旋风、1160 过早的埋葬、1095 活死人的呼声、
  685 万能地雷 阔剑式、1429 生还的宝札
- 天空龙站场循环：加 1427 无限的手札 x2（手牌上限不再卡 6 张）、1447 强欲之瓶（补牌）
- 保留三幻神里的天空龙 2515 与巨神兵 1910；副卡组/额外卡组清空为 0。
原卡组 20th Save File/tiankonglong.ydc 不改动。
"""
import os, struct

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
SRC = os.path.join(ROOT, "20th Save File", "tiankonglong.ydc")
TARGETS = [
    os.path.join(ROOT, "Yugi the Destiny", "Deck", "Expert", "CPU_9003.ydc"),
    os.path.join(ROOT, "Joey the Passion", "Deck", "Expert", "CPU_9003.ydc"),
    os.path.join(ROOT, "Yugi the Destiny", "Deck", "Expert_原始备份", "CPU_9003.ydc"),
]
MAGIC = bytes.fromhex("01fc1200eb82eb3f")

CUT_ONCE = [
    1205,  # 手札对换：给对面递牌，AI 用不明白
    1512,  # 幻想召唤师：额外卡组空
    751,   # 人造人-念力震慑者：封自己 4 张陷阱
    1033,  # 王宫的通告：封自己陷阱
    1063,  # 守墓的使魔
    729,   # 暗眼幻想师
    1116,  # 暗黑使魔
    1250,  # 疾风之暗黑骑士 盖亚：卡手
    1107,  # 光之追放者：卡自己死苏/过早/活死人
    1221,  # 手札抹杀：容易帮玩家过牌
    335,   # 黑洞：场上有神卡时会把自家神卡一起炸掉
    1061,  # 大风暴：会扫掉自家后场和神卡站场节奏
    1425,  # 激流葬：召唤怪兽时连同自家神卡一起清场
]
ADD = [
    968,   # 天使的施舍
    1079,  # 旋风
    1160,  # 过早的埋葬
    1095,  # 活死人的呼声
    685,   # 万能地雷 阔剑式
    1429,  # 生还的宝札
    1427,  # 无限的手札：天空龙站场时保留手牌
    1427,  # 无限的手札（第二张，提高上手率）
    1447,  # 强欲之瓶：补牌，配合天空龙手牌数量
]


def parse_deck(data):
    assert len(data) >= 10 and data[:8] == MAGIC, data[:8].hex()
    pos = 8
    sections = []
    for _ in range(3):
        assert pos + 2 <= len(data)
        n = struct.unpack_from("<H", data, pos)[0]
        pos += 2
        assert pos + n * 2 <= len(data)
        ids = list(struct.unpack_from(f"<{n}H", data, pos)) if n else []
        pos += n * 2
        sections.append(ids)
    assert pos == len(data), (pos, len(data))
    return sections


def build(data):
    main_deck, side_deck, extra_deck = parse_deck(data)
    removed = set()
    new_main = []
    for cid in main_deck:
        if cid in CUT_ONCE and cid not in removed:
            removed.add(cid)
            continue
        new_main.append(cid)
    missing = set(CUT_ONCE) - removed
    assert not missing, f"原卡组里缺少要删的卡: {missing}"
    new_main.extend(ADD)
    assert len(new_main) == 40, len(new_main)
    for cid in set(new_main):
        assert new_main.count(cid) <= 3, (cid, new_main.count(cid))
    out = bytearray(MAGIC)
    out += struct.pack("<H", len(new_main)) + struct.pack(f"<{len(new_main)}H", *new_main)
    out += struct.pack("<H", 0)  # side
    out += struct.pack("<H", 0)  # extra
    return bytes(out), new_main


def main():
    data = open(SRC, "rb").read()
    orig_main, orig_side, orig_extra = parse_deck(data)
    packed, new_main = build(data)
    print(f"src={SRC} len={len(data)} 原 main={len(orig_main)} side={len(orig_side)} extra={len(orig_extra)}")
    print(f"CPU_9003 加强版 main={len(new_main)} side=0 extra=0 len={len(packed)}")
    for dst in TARGETS:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, "wb") as f:
            f.write(packed)
        print("wrote", dst, "len", os.path.getsize(dst))


if __name__ == "__main__":
    main()
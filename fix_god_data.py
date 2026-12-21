"""修正三幻神卡牌数据：
- 天空龙(槽951) / 巨神兵(槽1108) 种族从 龙族(1) 改为 幻神兽族(5)
- 巨神兵 攻4000 / 守4000（原来守备力误设为3000）
prop 位域：attr[29-31] lvl[25-28] race[20-24] effect bit18 atk[9-17]*10 def[0-8]*10
"""
import os, struct

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]
RACE_DIVINE_BEAST = 5
SLOTS = {
    951: dict(name="天空龙", race=RACE_DIVINE_BEAST, atk=None, df=None),
    1108: dict(name="巨神兵", race=RACE_DIVINE_BEAST, atk=400, df=400),
}

def patch(game):
    path = os.path.join(ROOT, game, "Data", "bin#", "card_prop.bin")
    data = bytearray(open(path, "rb").read())
    changed = False
    for slot, cfg in SLOTS.items():
        p = struct.unpack_from("<I", data, slot * 4)[0]
        np = p
        # race bits 20-24
        np = (np & ~(0x1F << 20)) | (cfg["race"] << 20)
        if cfg["atk"] is not None:
            np = (np & ~(0x1FF << 9)) | (cfg["atk"] << 9)
        if cfg["df"] is not None:
            np = (np & ~0x1FF) | cfg["df"]
        if np != p:
            struct.pack_into("<I", data, slot * 4, np)
            changed = True
            print(f"  {game} {cfg['name']}: {p:#010x} -> {np:#010x} "
                  f"race={(np>>20)&0x1f} atk={((np>>9)&0x1ff)*10} def={(np&0x1ff)*10}")
        else:
            print(f"  {game} {cfg['name']}: 已是正确数据 {p:#010x}")
    if changed:
        open(path, "wb").write(data)
        print(f"  {game}: card_prop.bin 已写入")

if __name__ == "__main__":
    for g in GAMES:
        patch(g)
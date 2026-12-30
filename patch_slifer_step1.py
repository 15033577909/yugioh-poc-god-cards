"""
天空龙（欧西里斯的天空龙）第一步：攻守 = 手卡数 × 1000
1. 数据层：槽 951 <- 天空龙(ID 2515)，无限的手札(1427) 挪到槽 1110，intid[1427]=1110
2. exe：在效果分发处(0x56E013)增加对 ID 2515 的分支，跳到代码洞计算 hand*1000
对 Joey the Passion / Yugi the Destiny 两个游戏目录各做一遍；
全能启动器每次启动会把「模式exe」复制成 joey_pc_cn.exe，所以模式exe也必须一起打补丁。
重复运行安全：已打过补丁的文件自动跳过。
"""
import struct, shutil, os, glob

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]
AB = os.path.join(ROOT, "Aboriginal  Version", "Data")

SLIFER_ID = 2515
SLOT_SLIFER = 951          # 必须是 姆卡姆卡槽950 + 1（引擎异画约定）
SLOT_MOVE_TO = 1110       # 原「开发者致谢」广告卡槽 (id 1912)
ENC = 'gbk'

CAVE_OFF = 0x1D9A3E
PATCH_OFF = 0x16E013
PATCH_END = 0x16E032
TAIL_VA = 0x56E41E
ORIG = bytes.fromhex("056afeffff3d930000000f87fb03000033c98a889cf25600ff248d88f25600")

def get_u16(b, i): return struct.unpack_from('<H', b, i * 2)[0]
def set_u16(b, i, v): struct.pack_into('<H', b, i * 2, v)
def set_u32(b, i, v): struct.pack_into('<I', b, i * 4, v)
def set_text(b, i, w, s):
    raw = s.encode(ENC); assert len(raw) < w, (s, len(raw))
    b[i * w:(i + 1) * w] = raw + b'\x00' * (w - len(raw))

def patch_data(game):
    bindir = os.path.join(game, "Data", "bin#")
    bak = bindir + ".bak"
    if not os.path.exists(bak): shutil.copytree(bindir, bak)
    names = ["card_id.bin", "card_prop.bin", "card_namejpn.bin", "card_descjpn.bin",
             "card_pack.bin", "card_pass.bin", "card_intid.bin"]
    bins = {n: bytearray(open(os.path.join(bindir, n), 'rb').read()) for n in names}
    idb, prop, name, desc, pack, passwd, intid = (bins[n] for n in names)
    if get_u16(idb, SLOT_SLIFER) == SLIFER_ID:
        print("  数据已是天空龙，跳过"); return
    assert get_u16(idb, SLOT_MOVE_TO) == 1912, "1110 不是预期广告卡"
    assert get_u16(idb, SLOT_SLIFER) == 1427, "951 不是无限的手札"
    for b, w in [(idb, 2), (prop, 4), (pack, 2), (passwd, 4), (name, 64), (desc, 512)]:
        b[SLOT_MOVE_TO * w:(SLOT_MOVE_TO + 1) * w] = b[SLOT_SLIFER * w:(SLOT_SLIFER + 1) * w]
    set_u16(intid, 1427, SLOT_MOVE_TO)
    set_u16(idb, SLOT_SLIFER, SLIFER_ID)
    # 属性7 10星 幻神兽族(5) 效果标记(bit18) 攻0 守0
    set_u32(prop, SLOT_SLIFER, (7 << 29) | (10 << 25) | (5 << 20) | (1 << 18))
    set_u16(pack, SLOT_SLIFER, 7)
    set_u32(passwd, SLOT_SLIFER, 0xFFFFFFFF)
    set_text(name, SLOT_SLIFER, 64, "欧西里斯的天空龙")
    set_text(desc, SLOT_SLIFER, 512,
             "这张卡需要2只祭品（等级10）。攻击力·守备力变成自己手卡数量×１０００的数值。"
             "对方召唤·特殊召唤怪兽成功时，那只攻击表示的怪兽攻击力下降２０００，"
             "攻击力因此变成０的场合破坏（召雷弹）。")
    for n, b in bins.items(): open(os.path.join(bindir, n), 'wb').write(b)
    print("  数据已写入")

def patch_images(game):
    # 卡图文件名 = 卡ID十六进制高低字节互换：2515 = 0x09D3 -> "D309.bmp"；先用原版神卡图
    for sub in ("card", "mini"):
        dst = os.path.join(game, "Data", sub, "D309.bmp")
        if not os.path.exists(dst):
            shutil.copy2(os.path.join(AB, sub, "7707.bmp"), dst)
    print("  卡图 ok")

def build_cave():
    va = lambda o: 0x400000 + o
    c = bytearray()
    c += b'\x3D' + struct.pack('<I', SLIFER_ID)                   # cmp eax, 2515
    je = len(c); c += b'\x0F\x84\x00\x00\x00\x00'                   # je slifer
    c += bytes.fromhex("056afeffff")                                # add eax,-406
    c += bytes.fromhex("3d93000000")                                # cmp eax,147
    c += b'\x0F\x87' + struct.pack('<i', TAIL_VA - (va(CAVE_OFF) + len(c) + 6))  # ja tail
    c += bytes.fromhex("33c98a889cf25600ff248d88f25600")            # 原索引表跳转
    sl = len(c)
    struct.pack_into('<i', c, je + 2, (va(CAVE_OFF) + sl) - (va(CAVE_OFF) + je + 6))
    c += bytes.fromhex("8a866a5da500")                              # mov al,[esi+0xA55D6A] 自己手卡数（+2，对应手卡列表）
    c += bytes.fromhex("25ff000000")                                # and eax,0xff
    c += bytes.fromhex("69c0e8030000")                              # imul eax,eax,1000
    c += bytes.fromhex("8bd8895c2418")                              # mov ebx,eax ; mov [esp+0x18],ebx
    c += b'\xE9' + struct.pack('<i', TAIL_VA - (va(CAVE_OFF) + len(c) + 5))
    return c

def patch_exe(path):
    data = bytearray(open(path, 'rb').read())
    if len(data) < 0x1DA000: return
    if data[PATCH_OFF] == 0xE9:
        print(f"  {os.path.basename(path)}: 已打过补丁，跳过"); return
    if bytes(data[PATCH_OFF:PATCH_END]) != ORIG:
        print(f"  {os.path.basename(path)}: 补丁点字节不符，跳过！"); return
    assert all(b == 0 for b in data[CAVE_OFF:CAVE_OFF + 0x80]), "代码洞非空"
    if not os.path.exists(path + ".bak"): shutil.copy2(path, path + ".bak")
    c = build_cave()
    data[CAVE_OFF:CAVE_OFF + len(c)] = c
    data[PATCH_OFF:PATCH_END] = (b'\xE9' + struct.pack('<i', 0x400000 + CAVE_OFF - (0x400000 + PATCH_OFF + 5))
                                 + b'\x90' * (PATCH_END - PATCH_OFF - 5))
    try:
        open(path, 'wb').write(data)
    except PermissionError:
        print(f"  {os.path.basename(path)}: 文件被占用（游戏正在运行），下次启动前再运行本脚本即可"); return
    print(f"  {os.path.basename(path)}: 已打补丁")

if __name__ == '__main__':
    cave = build_cave()
    for g in GAMES:
        game = os.path.join(ROOT, g)
        print("==", g)
        patch_data(game); patch_images(game)
        for p in sorted(glob.glob(os.path.join(game, "*.exe"))):
            patch_exe(p)
    print("完成")

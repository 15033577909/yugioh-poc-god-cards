"""
天空龙 攻守=手卡数×1000 —— 修正版补丁
之前错把补丁点放在 0x56E013（只处理卡ID 386~615 的分支），天空龙ID 2515 走的是
0x56DE78 的 `cmp eax,0x267; jg 0x56E17B` 分支，从未进入补丁代码。
本脚本：1) 还原 0x56E013 的原字节  2) 在 0x56DE78 插入跳转  3) 重写代码洞
对所有游戏目录的 exe 生效，可重复运行。
"""
import struct, os, glob

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]
SLIFER_ID = 2515
CAVE_OFF = 0x1D9A3E
OLD_PATCH_OFF, OLD_PATCH_END = 0x16E013, 0x16E032
ORIG_OLD = bytes.fromhex("056afeffff3d930000000f87fb03000033c98a889cf25600ff248d88f25600")
HOOK_OFF = 0x16DE78                       # cmp eax,0x267 ; jg 0x56E17B  (11 bytes)
ORIG_HOOK = bytes.fromhex("3d670200000f8ff8020000")
JG_TARGET_VA = 0x56E17B
RESUME_VA = 0x56DE83
TAIL_VA = 0x56E41E

def build_cave():
    base = 0x400000 + CAVE_OFF
    c = bytearray()
    c += b'\x3D' + struct.pack('<I', SLIFER_ID)                       # cmp eax,2515
    je = len(c); c += b'\x0F\x84\x00\x00\x00\x00'                       # je slifer
    c += bytes.fromhex("3d67020000")                                    # cmp eax,0x267
    c += b'\x0F\x8F' + struct.pack('<i', JG_TARGET_VA - (base + len(c) + 6))   # jg 0x56E17B
    c += b'\xE9' + struct.pack('<i', RESUME_VA - (base + len(c) + 5))        # jmp 0x56DE83
    sl = len(c)
    struct.pack_into('<i', c, je + 2, (base + sl) - (base + je + 6))
    c += bytes.fromhex("8a86685da500")                                  # mov al,[esi+0xA55D68] 手卡数
    c += bytes.fromhex("25ff000000")                                    # and eax,0xff
    c += bytes.fromhex("69c0e8030000")                                  # imul eax,eax,1000
    c += bytes.fromhex("8bd8895c2418")                                  # mov ebx,eax ; mov [esp+0x18],ebx
    c += b'\xE9' + struct.pack('<i', TAIL_VA - (base + len(c) + 5))
    return c

def patch_exe(path):
    data = bytearray(open(path, 'rb').read())
    if len(data) < 0x1DA000: return
    if data[HOOK_OFF] == 0xE9 and bytes(data[OLD_PATCH_OFF:OLD_PATCH_END]) == ORIG_OLD \
            and len(data) == os.path.getsize(path + ".bak") and bytes(data[HOOK_OFF + 10:HOOK_OFF + 11]) == b'\x00':
        print(f"  {os.path.basename(path)}: 已是修正版，跳过"); return
    # 文件长度异常（上一版脚本少写 1 字节导致整体错位）时先从备份还原
    if os.path.exists(path + ".bak") and len(data) != os.path.getsize(path + ".bak"):
        data = bytearray(open(path + ".bak", 'rb').read()); print(f"  {os.path.basename(path)}: 已从备份还原")
    if data[OLD_PATCH_OFF] == 0xE9:
        data[OLD_PATCH_OFF:OLD_PATCH_END] = ORIG_OLD                    # 还原旧补丁点
    elif bytes(data[OLD_PATCH_OFF:OLD_PATCH_END]) != ORIG_OLD:
        print(f"  {os.path.basename(path)}: 0x56E013 字节不符，跳过！"); return
    if data[HOOK_OFF] != 0xE9:
        assert bytes(data[HOOK_OFF:HOOK_OFF + 11]) == ORIG_HOOK, "0x56DE78 字节不符"
        if not os.path.exists(path + ".bak"): shutil.copy2(path, path + ".bak")
        data[HOOK_OFF:HOOK_OFF + 11] = (b'\xE9' + struct.pack('<i', 0x400000 + CAVE_OFF - (0x400000 + HOOK_OFF + 5))
                                        + b'\x90' * 6)
    c = build_cave()
    data[CAVE_OFF:CAVE_OFF + len(c)] = c
    try:
        open(path, 'wb').write(data)
    except PermissionError:
        print(f"  {os.path.basename(path)}: 被占用（游戏运行中），稍后再运行"); return
    print(f"  {os.path.basename(path)}: 已打修正补丁")

import shutil
if __name__ == '__main__':
    for g in GAMES:
        print("==", g)
        for p in sorted(glob.glob(os.path.join(ROOT, g, "*.exe"))):
            patch_exe(p)
    print("完成")

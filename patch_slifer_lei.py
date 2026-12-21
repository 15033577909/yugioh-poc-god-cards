"""
天空龙「召雷弹」— 持续减攻版
效果：只要对方场上存在表侧表示的「欧西里斯的天空龙」（卡ID 2515），
      对方场上的怪兽攻击力 -2000（最低为 0）。
实现：hook 攻守计算函数 0x56DD30 的公共出口 0x56F27F，
      在函数返回前检查该怪物的对方场上是否有表侧天空龙，有则 [ebp+4] -= 2000 并钳到 0。
      对所有调用方（显示、战斗判定、AI 判定）统一生效。
      代码洞续用 0x5D9A75 起（0x5D9A3E 已被攻守=手卡×1000 补丁占用 55 字节）。
"""
import struct, os, glob, shutil
from keystone import Ks, KS_ARCH_X86, KS_MODE_32
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]
SLIFER_ID = 2515
EPILOGUE_OFF = 0x16F27F
ORIG_EPI = bytes.fromhex("5f5e5d5b83c430c3")
CAVE2_OFF = 0x1D9A75
CAVE2_VA = 0x400000 + CAVE2_OFF

def build_cave2():
    asm = f"""
        movzx eax, word ptr [ebp]
        and eax, 0xfff
        jz epilogue
        cmp eax, 0xfff
        je epilogue
        cmp eax, {SLIFER_ID}
        je epilogue
        mov edx, dword ptr [esp+0x44]
        and edx, 1
        xor edx, 1
        imul edx, edx, 0xD44
        add edx, 0xA55D74
        mov ecx, 5
    loop1:
        movzx eax, word ptr [edx]
        and eax, 0xfff
        jz next1
        cmp eax, 0xfff
        je next1
        test byte ptr [edx+6], 2
        jz next1
        push ecx
        push edx
        push eax
        call 0x4022E0
        add esp, 4
        pop edx
        pop ecx
        and eax, 0xffff
        cmp eax, {SLIFER_ID}
        je found
    next1:
        add edx, 0x90
        dec ecx
        jnz loop1
        jmp epilogue
    found:
        sub dword ptr [ebp+4], 2000
        cmp dword ptr [ebp+4], 0
        jge epilogue
        mov dword ptr [ebp+4], 0
    epilogue:
        pop edi
        pop esi
        pop ebp
        pop ebx
        add esp, 0x30
        ret
    """
    ks = Ks(KS_ARCH_X86, KS_MODE_32)
    enc, _ = ks.asm(asm, CAVE2_VA)
    return bytes(enc)

def patch_exe(path):
    data = bytearray(open(path, 'rb').read())
    if len(data) < 0x1DA000:
        print(f"  {os.path.basename(path)}: 长度异常，跳过"); return
    cave = build_cave2()
    if data[EPILOGUE_OFF] == 0xE9 and data[CAVE2_OFF:CAVE2_OFF + len(cave)] == cave:
        print(f"  {os.path.basename(path)}: 已打过召雷弹补丁，跳过"); return
    assert bytes(data[EPILOGUE_OFF:EPILOGUE_OFF + 8]) == ORIG_EPI, f"{path} 出口字节不符: {data[EPILOGUE_OFF:EPILOGUE_OFF+8].hex()}"
    if not os.path.exists(path + ".bak"):
        shutil.copy2(path, path + ".bak")
    rel = CAVE2_VA - (0x400000 + EPILOGUE_OFF + 5)
    data[EPILOGUE_OFF:EPILOGUE_OFF + 8] = b'\xE9' + struct.pack('<i', rel) + b'\x90\x90\x90'
    data[CAVE2_OFF:CAVE2_OFF + len(cave)] = cave
    try:
        open(path, 'wb').write(data)
    except PermissionError:
        print(f"  {os.path.basename(path)}: 被占用（游戏运行中）"); return
    print(f"  {os.path.basename(path)}: 已打召雷弹补丁 ({len(cave)} 字节)")

if __name__ == '__main__':
    for g in GAMES:
        print("==", g)
        for p in sorted(glob.glob(os.path.join(ROOT, g, "*.exe"))):
            patch_exe(p)
    print("完成")
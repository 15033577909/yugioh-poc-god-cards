"""
天空龙/巨神兵 魔陷取对象免疫补丁（攻击反应自动取对象陷阱）

审计发现：陷阱卡里有 3 张攻击宣言响应陷阱，效果表 +8 目标筛选回调为 0，
它们发动时由事件直接把“攻击怪兽”写入陷阱记录的 +0x10/+0x11，
结算统一走 0x58D660（按卡号分派），完全不经过现有目标选择钩子：
  - 0x44a 神圣标枪 : 以攻击怪兽为对象，回复其攻击力 LP
  - 0x4be 魔法筒   : 以攻击怪兽为对象，无效攻击并给其控制者伤害
  - 0x587 弱化之假面 : 以攻击怪兽为对象，攻击力下降700
  - 0x3c0 攻击无力化 : 以攻击怪兽为对象，无效攻击并结束战斗阶段（反击陷阱）
若玩家用表侧天空龙/巨神兵攻击，AI 可以发动这些陷阱并绕过免疫。

修复：
  A 0x58D6B8 -> 0x44a 分支（0x58D660 内）
  B 0x58D780 -> 0x4be 分支（0x58D660 内）
  C 0x58D808 -> 0x587 分支（0x58D660 内）
  D 0x58CF5B -> 0x3c0 攻击无力化结算入口
此时能拿到主动卡记录 ebx/esi 和目标 owner/zone（+0x10/+0x11）；
调用共享 BLOCK(0x5EA300)，命中则直接跳到各函数收尾，不执行效果。
不共用0x58d660的落穴类已在 patch_slifer_traphole_fix.py 中处理。
"""
import os, struct
from keystone import Ks, KS_ARCH_X86, KS_MODE_32

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]

STUB_BASE = 0x5D9E40
STUB_LIMIT = 0x5D9ED0
# 0x5D9ED0..0x5D9F02 会压到召雷弹运行时表 TABLE=0x5D9F00，攻击无力化 stub 单独迁到这里
STUB_OVERRIDES = {"attack_negate": 0x5D9C21}
BLOCK_VA = 0x5EA300
EPILOGUE_VA = 0x58D852

SITES = [
    # (name, hook_va, orig_len, orig_bytes, orig_asm, cont_va)
    ("holy_lance", 0x58D6B8, 5, bytes.fromhex("a0ec77a500"),
     "mov al, byte ptr [0xa577ec]", 0x58D6BD),
    ("magic_cylinder", 0x58D780, 5, bytes.fromhex("a0ec77a500"),
     "mov al, byte ptr [0xa577ec]", 0x58D785),
    ("weaken_mask", 0x58D808, 5, bytes.fromhex("83e6018d04"),
     "and esi, 1\n lea eax, [esi+esi*2]", 0x58D80E),
    # D: 攻击无力化结算 0x58CF50：esi=陷阱记录，+0x10=owner，+0x11=zone，收尾 0x58CF99
    ("attack_negate", 0x58CF5B, 5, bytes.fromhex("8a561033c0"),
     "mov dl, byte ptr [esi+0x10]\n xor eax, eax", 0x58CF60),
]


def asm(code, va):
    ks = Ks(KS_ARCH_X86, KS_MODE_32)
    enc, _ = ks.asm(code, va)
    return bytes(enc)


def build():
    cur = STUB_BASE
    out = []
    for name, hook_va, n, orig, orig_asm, cont in SITES:
        sva = STUB_OVERRIDES.get(name, cur)
        if name == "attack_negate":
            pre = f"""
                pushfd
                pushad
                mov ecx, esi
                movzx eax, byte ptr [esi+0x11]
                and eax, 0xf
                shl eax, 8
                movzx edx, byte ptr [esi+0x10]
                and edx, 1
                or edx, eax
                call {hex(BLOCK_VA)}
                test al, al
                jnz blocked
            """
            epi = "0x58CF99"
        else:
            pre = f"""
                pushfd
                pushad
                mov ecx, ebx
                mov eax, esi
                and eax, 1
                mov edx, edi
                and edx, 0xf
                shl edx, 8
                or edx, eax
                call {hex(BLOCK_VA)}
                test al, al
                jnz blocked
            """
            epi = hex(EPILOGUE_VA)
        stub = asm(f"""
            {pre}
            popad
            popfd
            {orig_asm}
            jmp {hex(cont)}

        blocked:
            popad
            popfd
            jmp {epi}
        """, sva)
        hook = b'\xe9' + struct.pack('<i', sva - (hook_va + 5))
        out.append((name, hook_va, n, orig, sva, stub, hook))
        if name not in STUB_OVERRIDES:
            cur = sva + ((len(stub) + 7) & ~7)
    assert cur <= STUB_LIMIT, (hex(cur), hex(STUB_LIMIT))
    assert STUB_OVERRIDES["attack_negate"] + len(out[-1][5]) <= 0x5D9CB0
    return out


def patch_bytes(data):
    blocks = build()
    # 只清 STUB_BASE..STUB_LIMIT 的旧顺序区，绝不碰 TABLE(0x5D9F00)
    data[STUB_BASE - 0x400000:STUB_LIMIT - 0x400000] = b'\x00' * (STUB_LIMIT - STUB_BASE)
    # 清掉旧 attack_negate stub(0x5D9ED0..0x5D9F02) 残留（尾部曾压到 TABLE[0..2]）
    data[0x5D9ED0 - 0x400000:0x5D9F03 - 0x400000] = b'\x00' * 0x33
    for name, va, n, orig, sva, stub, hook in blocks:
        off = va - 0x400000
        cur = bytes(data[off:off + n])
        if cur != orig:
            target = cur[0] == 0xE9 and va + 5 + struct.unpack_from('<i', cur, 1)[0]
            if target != sva and not (name == "attack_negate" and target == 0x5D9ED0):
                raise RuntimeError(f"{name}: unexpected bytes {cur.hex()}")
        data[va - 0x400000:va - 0x400000 + n] = hook
        data[sva - 0x400000:sva - 0x400000 + len(stub)] = stub
    return blocks


def patch_file(path):
    data = bytearray(open(path, 'rb').read())
    blocks = patch_bytes(data)
    try:
        open(path, 'wb').write(data)
        return blocks, True
    except PermissionError:
        return blocks, False


def live_patch_running(blocks):
    import ctypes, ctypes.wintypes as wt
    k32 = ctypes.windll.kernel32; psapi = ctypes.windll.psapi
    class PE32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD),
                    ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                    ("szExeFile", wt.WCHAR * 260)]
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = k32.CreateToolhelp32Snapshot(0x2, 0); pe = PE32W(); pe.dwSize = ctypes.sizeof(pe)
    ok = k32.Process32FirstW(snap, ctypes.byref(pe)); pids = []
    while ok:
        if pe.szExeFile.lower() == 'joey_pc_cn.exe': pids.append(pe.th32ProcessID)
        ok = k32.Process32NextW(snap, ctypes.byref(pe))
    k32.CloseHandle(snap)
    done = []
    for pid in pids:
        h = k32.OpenProcess(0x1F0FFF, False, pid)
        if not h: continue
        try:
            mods = (wt.HMODULE * 1024)(); need = wt.DWORD()
            if not psapi.EnumProcessModules(h, ctypes.byref(mods), ctypes.sizeof(mods), ctypes.byref(need)): continue
            base = mods[0]; old = wt.DWORD(); w = ctypes.c_size_t(0)
            for name, va, n, orig, sva, stub, hook in blocks:
                a1 = base + sva - 0x400000; a2 = base + va - 0x400000
                k32.VirtualProtectEx(h, ctypes.c_void_p(a1), len(stub), 0x40, ctypes.byref(old))
                k32.VirtualProtectEx(h, ctypes.c_void_p(a2), n, 0x40, ctypes.byref(old))
                w = ctypes.c_size_t(0)
                if not k32.WriteProcessMemory(h, ctypes.c_void_p(a1), stub, len(stub), ctypes.byref(w)):
                    print(f'[LIVE] pid {pid} {name}: stub write failed err={k32.GetLastError()}'); continue
                w = ctypes.c_size_t(0)
                if not k32.WriteProcessMemory(h, ctypes.c_void_p(a2), hook, n, ctypes.byref(w)):
                    print(f'[LIVE] pid {pid} {name}: hook write failed err={k32.GetLastError()}'); continue
            k32.FlushInstructionCache(h, ctypes.c_void_p(base), 0x1F0000)
            done.append(pid); print(f'[LIVE] pid {pid}: attack-trap hooks installed')
        finally:
            k32.CloseHandle(h)
    return done


def main():
    blocks = build()
    for name, va, n, orig, sva, stub, hook in blocks:
        print(f"{name}: hook {va:#x} -> {sva:#x}, {len(stub)}B, hook={hook.hex()}")
    for g in GAMES:
        bs, ok = patch_file(os.path.join(ROOT, g, 'joey_pc_cn.exe'))
        print(f"[{'OK' if ok else 'LOCKED'}] {g}")
    live_patch_running(blocks)


if __name__ == '__main__':
    main()
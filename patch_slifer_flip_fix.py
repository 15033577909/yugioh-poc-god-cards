"""
天空龙召雷弹：修复对方“反转召唤”漏触发。

原因：
  反转召唤在动作 0x7F 的处理函数 0x407C70 里完成；它在 state=2 时于
  0x407D2D 改写场上记录 +6 的表示形式/表侧位，但原来只钩了动作 0x80
  (0x407E60 -> 0x407F19) 的翻开路径，所以反转召唤不会写入召雷弹 TABLE。

修复：
  hook 0x407D2D (6 bytes: 66 89 4F 06 75 12) -> stub 0x5D9A97
  仅当“原来里侧、改完后表侧”时调用共享 CHECK(0x5D9B40)；其他情况完全按原逻辑走。
  同时把 attack_negate 旧 stub 从 0x5D9ED0 迁出（原位置尾部压到 TABLE 0x5D9F00）。
"""
import os, struct, ctypes, ctypes.wintypes as wt
from keystone import Ks, KS_ARCH_X86, KS_MODE_32

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]

HOOK_VA = 0x407D2D
HOOK_ORIG = bytes.fromhex("66894f067512")
STUB_VA = 0x5D9A97
CHECK_VA = 0x5D9B40
CONT_45 = 0x407D45
CONT_33 = 0x407D33

# attack_negate 旧 stub 与 TABLE(0x5D9F00) 重叠，迁到 0x5D9C21
ATKTRAP_STUB_NEW = 0x5D9C21
ATKTRAP_HOOK_VA = 0x58CF5B
ATKTRAP_HOOK_ORIG = bytes.fromhex("8a561033c0")


def asm(code, va):
    ks = Ks(KS_ARCH_X86, KS_MODE_32)
    enc, _ = ks.asm(code, va)
    return bytes(enc)


def build_flip_stub():
    code = f"""
        test byte ptr [edi+6], 2
        mov word ptr [edi+6], cx
        jz old_down
        test cl, 2
        jz cont33
        jmp {hex(CONT_45)}
    old_down:
        test cl, 2
        jz cont33
        call {hex(CHECK_VA)}
        jmp {hex(CONT_45)}
    cont33:
        jmp {hex(CONT_33)}
    """
    stub = asm(code, STUB_VA)
    assert len(stub) <= 0x5D9B00 - STUB_VA, (len(stub), hex(STUB_VA + len(stub)))
    return stub


def hook_bytes(va, target, n=6):
    return b'\xe9' + struct.pack('<i', target - (va + 5)) + b'\x90' * (n - 5)


def build_attack_negate_stub():
    """与 patch_slifer_attacktrap_fix.py 的 attack_negate 分支一致，仅换地址重新汇编"""
    BLOCK_VA = 0x5EA300
    code = f"""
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
        popad
        popfd
        mov dl, byte ptr [esi+0x10]
        xor eax, eax
        jmp 0x58CF60
    blocked:
        popad
        popfd
        jmp 0x58CF99
    """
    stub = asm(code, ATKTRAP_STUB_NEW)
    assert ATKTRAP_STUB_NEW + len(stub) <= 0x5D9CB0, (len(stub), hex(ATKTRAP_STUB_NEW + len(stub)))
    return stub


def patch_data(data):
    flip_stub = build_flip_stub()
    atk_stub = build_attack_negate_stub()
    hook = hook_bytes(HOOK_VA, STUB_VA, len(HOOK_ORIG))
    atk_hook = hook_bytes(ATKTRAP_HOOK_VA, ATKTRAP_STUB_NEW, 5)

    off = HOOK_VA - 0x400000
    cur = bytes(data[off:off + len(HOOK_ORIG)])
    if cur != HOOK_ORIG and cur != hook:
        raise RuntimeError(f"flip hook unexpected bytes @{HOOK_VA:#x}: {cur.hex()}")

    aoff = ATKTRAP_HOOK_VA - 0x400000
    acur = bytes(data[aoff:aoff + 5])
    if acur != ATKTRAP_HOOK_ORIG and acur[0] != 0xE9:
        raise RuntimeError(f"attack_negate hook unexpected bytes @{ATKTRAP_HOOK_VA:#x}: {acur.hex()}")

    data[STUB_VA - 0x400000:STUB_VA - 0x400000 + len(flip_stub)] = flip_stub
    data[ATKTRAP_STUB_NEW - 0x400000:ATKTRAP_STUB_NEW - 0x400000 + len(atk_stub)] = atk_stub
    data[off:off + len(HOOK_ORIG)] = hook
    data[aoff:aoff + 5] = atk_hook
    # 清掉旧 attack_negate stub(0x5D9ED0..0x5D9F02) 残留（尾部曾压到 TABLE[0..2]）
    data[0x1D9ED0:0x1D9F03] = b'\x00' * 0x33
    return flip_stub, atk_stub, hook, atk_hook


def patch_file(path):
    data = bytearray(open(path, 'rb').read())
    res = patch_data(data)
    try:
        with open(path, 'wb') as f:
            f.write(data)
        return res, True
    except PermissionError:
        return res, False


def find_game_pids():
    k32 = ctypes.windll.kernel32
    class PE32W(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD),
                    ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                    ("szExeFile", wt.WCHAR * 260)]
    k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    pe = PE32W(); pe.dwSize = ctypes.sizeof(pe)
    ok = k32.Process32FirstW(snap, ctypes.byref(pe)); pids = []
    while ok:
        if pe.szExeFile.lower() == 'joey_pc_cn.exe':
            pids.append(pe.th32ProcessID)
        ok = k32.Process32NextW(snap, ctypes.byref(pe))
    k32.CloseHandle(snap)
    return pids


def live_patch():
    k32 = ctypes.windll.kernel32; psapi = ctypes.windll.psapi
    flip_stub = build_flip_stub()
    atk_stub = build_attack_negate_stub()
    hook = hook_bytes(HOOK_VA, STUB_VA, len(HOOK_ORIG))
    atk_hook = hook_bytes(ATKTRAP_HOOK_VA, ATKTRAP_STUB_NEW, 5)
    done = []
    for pid in find_game_pids():
        h = k32.OpenProcess(0x1F0FFF, False, pid)
        if not h:
            print(f'[LIVE] pid {pid}: OpenProcess failed err={k32.GetLastError()}'); continue
        try:
            mods = (wt.HMODULE * 1024)(); need = wt.DWORD()
            if not psapi.EnumProcessModules(h, ctypes.byref(mods), ctypes.sizeof(mods), ctypes.byref(need)):
                print(f'[LIVE] pid {pid}: EnumProcessModules failed'); continue
            base = mods[0]; old = wt.DWORD()
            writes = [
                (base + STUB_VA - 0x400000, flip_stub),
                (base + ATKTRAP_STUB_NEW - 0x400000, atk_stub),
                (base + HOOK_VA - 0x400000, hook),
                (base + ATKTRAP_HOOK_VA - 0x400000, atk_hook),
            ]
            # 先写 stub，再切换 hook
            for addr, blob in writes:
                k32.VirtualProtectEx(h, ctypes.c_void_p(addr), len(blob), 0x40, ctypes.byref(old))
                w = ctypes.c_size_t(0)
                if not k32.WriteProcessMemory(h, ctypes.c_void_p(addr), blob, len(blob), ctypes.byref(w)):
                    raise RuntimeError(f'WriteProcessMemory {addr:#x} failed err={k32.GetLastError()}')
            k32.FlushInstructionCache(h, ctypes.c_void_p(base), 0x1F0000)
            done.append(pid)
            print(f'[LIVE] pid {pid}: flip hook -> {STUB_VA:#x}, attack_negate stub -> {ATKTRAP_STUB_NEW:#x}')
        finally:
            k32.CloseHandle(h)
    return done


def main():
    fs = build_flip_stub(); ats = build_attack_negate_stub()
    print(f'flip stub {STUB_VA:#x}: {len(fs)}B {fs.hex()}')
    print(f'attack_negate stub {ATKTRAP_STUB_NEW:#x}: {len(ats)}B {ats.hex()}')
    print(f'flip hook {HOOK_VA:#x}: {hook_bytes(HOOK_VA, STUB_VA, 6).hex()}')
    for g in GAMES:
        path = os.path.join(ROOT, g, 'joey_pc_cn.exe')
        res, ok = patch_file(path)
        print(f"[{'OK' if ok else 'LOCKED'}] {g}")
        if not ok:
            # 写临时补丁副本，供热替换/退出后覆盖使用
            data = bytearray(open(path, 'rb').read())
            patch_data(data)
            tmp = os.path.join(ROOT, g, 'joey_pc_cn.patched.tmp')
            open(tmp, 'wb').write(data)
            print(f'  saved patched copy: {tmp}')
    live_patch()


if __name__ == '__main__':
    main()
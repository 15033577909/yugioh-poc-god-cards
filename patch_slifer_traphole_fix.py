"""
天空龙/巨神兵 魔陷取对象免疫补丁（落穴类召唤反应陷阱结算拦截）

问题：
  落穴(0x3ea)、粘胶带之家(0x2a8)、捕鼠夹(0x2a9) 效果表 +8 目标筛选回调为 0，
  它们是在召唤成功时直接把“被召唤的那只怪兽”作为目标记入卡记录 +0x10，
  结算时由 0x58D380 读取该目标并调用 0x577880 破坏，不经过通用目标合法性
  包装函数，也不经过 AI 的 0x5B3D80 目标选择函数，所以之前的取对象免疫
  拦不住，表侧天空龙/巨神兵会被炸进墓地。

修复：
  在 0x58D468（0x58D380 确认目标后调用 0x577880 破坏之前）挂钩，
  用已有 BLOCK 判定 (0x5EA300) 检查主动卡（陷阱）和候选目标；
  若目标是表侧天空龙(0x9D3)/巨神兵(0x776) 且主动卡是魔法/陷阱，则跳过破坏。
  代码放在空闲零区 0x5EA728 起（boot 0x5EA700..0x5EA720 与 act111 0x5EA780 之间）。
"""
import os, struct
from keystone import Ks, KS_ARCH_X86, KS_MODE_32

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]

HOOK_OFF = 0x18D468
HOOK_VA = 0x400000 + HOOK_OFF
HOOK_ORIG = bytes.fromhex("565753e810")

STUB_VA = 0x5EA728
STUB_OFF = STUB_VA - 0x400000
STUB_MAX = 0x5EA780 - STUB_VA

BLOCK_VA = 0x5EA300
DESTROY_VA = 0x577880
RETURN_VA = 0x58D473


def asm(code, va):
    ks = Ks(KS_ARCH_X86, KS_MODE_32)
    enc, _ = ks.asm(code, va)
    return bytes(enc)


def build_stub():
    code = f"""
        pushfd
        pushad
        mov ecx, ebx
        mov edx, edi
        and edx, 1
        mov eax, esi
        and eax, 0xf
        shl eax, 8
        or edx, eax
        call {hex(BLOCK_VA)}
        test al, al
        jnz blocked

        popad
        popfd
        push esi
        push edi
        push ebx
        call {hex(DESTROY_VA)}
        add esp, 0xc
        jmp {hex(RETURN_VA)}

    blocked:
        popad
        popfd
        jmp {hex(RETURN_VA)}
    """
    return asm(code, STUB_VA)


def build_hook():
    return b'\xe9' + struct.pack('<i', STUB_VA - (HOOK_VA + 5))


def patch_bytes(data):
    hook = build_hook(); stub = build_stub()
    assert len(stub) <= STUB_MAX, (len(stub), STUB_MAX)
    cur = bytes(data[HOOK_OFF:HOOK_OFF + 5])
    if cur != HOOK_ORIG:
        if cur[0] == 0xE9 and 0x400000 + HOOK_OFF + 5 + struct.unpack_from('<i', cur, 1)[0] == STUB_VA:
            pass
        else:
            raise RuntimeError(f"hook site unexpected: {cur.hex()}")
    data[STUB_OFF:STUB_OFF + len(stub)] = stub
    data[STUB_OFF + len(stub):STUB_VA - 0x400000 + STUB_MAX] = b'\x00' * (STUB_MAX - len(stub))
    data[HOOK_OFF:HOOK_OFF + 5] = hook
    return len(stub)


def patch_file(path):
    data = bytearray(open(path, 'rb').read())
    n = patch_bytes(data)
    try:
        with open(path, 'wb') as f: f.write(data)
        return n, True
    except PermissionError:
        return n, False


def live_patch_running():
    import ctypes, ctypes.wintypes as wt
    k32 = ctypes.windll.kernel32; psapi = ctypes.windll.psapi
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
        if pe.szExeFile.lower() == 'joey_pc_cn.exe': pids.append(pe.th32ProcessID)
        ok = k32.Process32NextW(snap, ctypes.byref(pe))
    k32.CloseHandle(snap)
    stub = build_stub(); hook = build_hook(); done = False
    for pid in pids:
        h = k32.OpenProcess(0x1F0FFF, False, pid)
        if not h:
            print(f'[LIVE] pid {pid}: OpenProcess failed'); continue
        try:
            mods = (wt.HMODULE * 1024)(); need = wt.DWORD()
            if not psapi.EnumProcessModules(h, ctypes.byref(mods), ctypes.sizeof(mods), ctypes.byref(need)):
                continue
            base = mods[0]; old = wt.DWORD(); w = ctypes.c_size_t(0)
            a1 = base + STUB_OFF; a2 = base + HOOK_OFF
            k32.VirtualProtectEx(h, ctypes.c_void_p(a1), len(stub), 0x40, ctypes.byref(old))
            k32.VirtualProtectEx(h, ctypes.c_void_p(a2), len(hook), 0x40, ctypes.byref(old))
            if not k32.WriteProcessMemory(h, ctypes.c_void_p(a1), stub, len(stub), ctypes.byref(w)):
                print(f'[LIVE] pid {pid}: stub write failed err={k32.GetLastError()}'); continue
            w = ctypes.c_size_t(0)
            if not k32.WriteProcessMemory(h, ctypes.c_void_p(a2), hook, len(hook), ctypes.byref(w)):
                print(f'[LIVE] pid {pid}: hook write failed err={k32.GetLastError()}'); continue
            k32.FlushInstructionCache(h, ctypes.c_void_p(a2), len(hook))
            print(f'[LIVE] pid {pid}: patched hook={hook.hex()} stub={len(stub)}B')
            done = True
        finally:
            k32.CloseHandle(h)
    return done


def main():
    stub = build_stub(); hook = build_hook()
    print(f"stub={len(stub)} bytes (limit {STUB_MAX}), at {STUB_VA:#x}, hook={hook.hex()}")
    for g in GAMES:
        n, ok = patch_file(os.path.join(ROOT, g, 'joey_pc_cn.exe'))
        print(f"[{'OK' if ok else 'LOCKED'}] {g}: stub={n}")
    live_patch_running()


if __name__ == '__main__':
    main()
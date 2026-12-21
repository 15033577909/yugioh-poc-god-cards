"""
天空龙/巨神兵 魔陷取对象免疫补丁（修复 AI 目标选择绕过问题）

问题：
  对死者的供奉(0x3ff) 自身的目标筛选回调 0x57A9A0 是直接由 AI 目标选择函数
  0x5B3D80 内联调用的（0x5B3DEC 从效果表 +8 取回调指针），绕过了此前挂钩的
  0x59DC50/0x59DCA0/0x59DD20/0x59DD90 四个通用目标合法性包装函数，
  所以 AI 仍能把表侧天空龙/巨神兵选为目标并破坏。

修复：
  在 0x5B3DE5 处挂钩（0x5B3D80 遍历双方怪兽区选目标时、调用效果表目标筛选
  回调之前），统一调用已有 BLOCK 判定 (0x5EA300)；若候选目标是表侧天空龙
  (2515) 或巨神兵(1910) 且效果卡是魔法/陷阱，则直接跳过该候选目标。

代码放到 .rdata 空闲零区 0x5EA640 起，不覆盖现有补丁。
"""
import os, struct, sys
from keystone import Ks, KS_ARCH_X86, KS_MODE_32

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]

HOOK_OFF = 0x1B3DE5
HOOK_VA = 0x400000 + HOOK_OFF
HOOK_ORIG = bytes.fromhex("85c07c2b8d")   # test eax,eax; jl +0x2b; 第1字节 lea eax,[eax+eax*2]

STUB_VA = 0x5EA640
STUB_OFF = STUB_VA - 0x400000
STUB_MAX = 0x5EA700 - STUB_VA   # 到下一个已有代码块(boot 0x5EA700)之前的空闲区

BLOCK_VA = 0x5EA300


def asm(code, va):
    ks = Ks(KS_ARCH_X86, KS_MODE_32)
    enc, _ = ks.asm(code, va)
    return bytes(enc)


def build_stub():
    code = f"""
        pushfd
        pushad

        mov ecx, dword ptr [esp + 0x50]
        mov edx, dword ptr [esp + 0x14]
        and edx, 0xff
        movzx eax, bl
        shl eax, 8
        or edx, eax
        call {hex(BLOCK_VA)}
        test al, al
        jnz blocked_candidate

        popad
        popfd
        test eax, eax
        jl go_score
        lea eax, [eax + eax*2]
        mov eax, dword ptr [eax*8 + 0x5ED0B0]
        test eax, eax
        je go_score
        xor ecx, ecx
        mov ch, bl
        mov cl, dl
        mov edx, dword ptr [esp + 0x2c]
        push ecx
        push edx
        call eax
        add esp, 8
        test eax, eax
        je 0x5B3EC6
        jmp 0x5B3E10

    go_score:
        jmp 0x5B3E14

    blocked_candidate:
        popad
        popfd
        jmp 0x5B3EC6
    """
    return asm(code, STUB_VA)


def build_hook():
    rel = STUB_VA - (HOOK_VA + 5)
    return b'\xe9' + struct.pack('<i', rel)


def patch_bytes(data):
    hook = build_hook()
    stub = build_stub()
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
        with open(path, 'wb') as f:
            f.write(data)
        return n, True
    except PermissionError:
        return n, False


def live_patch_running():
    import ctypes, ctypes.wintypes as wt
    k32 = ctypes.windll.kernel32
    psapi = ctypes.windll.psapi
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
    stub = build_stub(); hook = build_hook()
    done = False
    for pid in pids:
        h = k32.OpenProcess(0x1F0FFF, False, pid)
        if not h:
            print(f'[LIVE] pid {pid}: OpenProcess failed err={k32.GetLastError()}'); continue
        try:
            mods = (wt.HMODULE * 1024)(); need = wt.DWORD()
            if not psapi.EnumProcessModules(h, ctypes.byref(mods), ctypes.sizeof(mods), ctypes.byref(need)):
                print(f'[LIVE] pid {pid}: EnumProcessModules failed'); continue
            base = mods[0]
            old = wt.DWORD(); w = ctypes.c_size_t(0)
            a1 = base + STUB_OFF; l1 = len(stub)
            a2 = base + HOOK_OFF; l2 = len(hook)
            k32.VirtualProtectEx(h, ctypes.c_void_p(a1), l1, 0x40, ctypes.byref(old))
            k32.VirtualProtectEx(h, ctypes.c_void_p(a2), l2, 0x40, ctypes.byref(old))
            if not k32.WriteProcessMemory(h, ctypes.c_void_p(a1), stub, l1, ctypes.byref(w)) or w.value != l1:
                print(f'[LIVE] pid {pid}: write stub failed err={k32.GetLastError()}'); continue
            if not k32.WriteProcessMemory(h, ctypes.c_void_p(a2), hook, l2, ctypes.byref(w)) or w.value != l2:
                print(f'[LIVE] pid {pid}: write hook failed err={k32.GetLastError()}'); continue
            k32.FlushInstructionCache(h, ctypes.c_void_p(a2), l2)
            buf = ctypes.create_string_buffer(5); r = ctypes.c_size_t(0)
            k32.ReadProcessMemory(h, ctypes.c_void_p(a2), buf, 5, ctypes.byref(r))
            print(f'[LIVE] pid {pid}: patched hook={buf.raw.hex()} stub={len(stub)}B')
            done = True
        finally:
            k32.CloseHandle(h)
    return done


def main():
    stub = build_stub(); hook = build_hook()
    print(f"stub={len(stub)} bytes (limit {STUB_MAX}), at {STUB_VA:#x}, hook={hook.hex()}")
    for g in GAMES:
        p = os.path.join(ROOT, g, 'joey_pc_cn.exe')
        n, ok = patch_file(p)
        print(f"[{'OK' if ok else 'LOCKED'}] {g}: file {'patched' if ok else 'locked'} stub={n}")
    live_patch_running()


if __name__ == '__main__':
    main()

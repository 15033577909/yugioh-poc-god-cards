"""
欧贝利斯克的巨神兵 —— 灵魂能量MAX 主动效果补丁（Power of Chaos 20th Anniversary）

交互流程：
  1. 自己主要阶段1/2点击表侧巨神兵：给巨神兵套上游戏原生选中光圈 + 音效，进入“选择2只祭品”状态。
     即使巨神兵本回合已经不能变表示形式（点击时触发 help04），也会在 help04 钩子里正常发动效果。
  2. 依次点击自己场上另外两只怪兽：每只套上原生选中光圈（和通常召唤选祭品一样的黄圈）。
     选满2只后：两只祭品各入队 0x57（解放）+ 0x95（送墓/清理），随后对方全场怪兽各入队 0x79（破坏送墓）。
  3. 选择过程中再点巨神兵不会取消，只刷新光圈/音效；阶段或回合变化会清掉未完成的选择与光圈。

拦截点：
  - 0x5752F3：变表示形式函数 0x575210 入队 0x7F 前；处理可变更表示形式怪兽的点击。
  - 0x45E240：帮助提示编号设置函数；拦截 help04（表示形式已决定），让巨神兵和选祭品不受形式限制。
"""

import os
import struct
from keystone import Ks, KS_ARCH_X86, KS_MODE_32

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]

OBELISK_INT_ID = 0x776

HOOK_OFF = 0x1752F3
HOOK_VA = 0x400000 + HOOK_OFF
HOOK_ORIG = bytes.fromhex("83ca7f52e8")
RETURN_AFTER_ENQ = 0x5752FF

HELP_HOOK_OFF = 0x5E240
HELP_HOOK_VA = 0x400000 + HELP_HOOK_OFF
HELP_HOOK_ORIG = bytes.fromhex("8b442404a3e4be5e00c3")

OLD_HOOK_OFF = 0x1BAC73
OLD_HOOK_ORIG = bytes.fromhex("85c0743b8b")

CAVE_VA = 0x5EABF0
CAVE_END_VA = 0x5EB000
CAVE_MAX = CAVE_END_VA - CAVE_VA

# 状态变量（放在 0x5EA84A~0x5EA880 的空洞中）
MODE_T = 0x5EA850       # 0=未选择 1=正在选祭品
SEL1_T = 0x5EA854
SEL2_T = 0x5EA858
OBZONE_T = 0x5EA85C
SELMARK_T = 0x5EA860    # 进入选择时的相位字，用于检测阶段/回合变化

# 小工具函数（放在 0x5EAB1E~0x5EAB80 的空洞中）
HL_ADD_VA = 0x5EAB20
HL_DEL_VA = 0x5EAB40
LOG13_VA = 0x5EAB60     # 日志助手：eax=v1, ecx=v2 -> type13
# 新增可执行段 .obk (RVA 0x65E000, VA 0xA5E000)：放巨神兵帮助钩子和发动动画，
# 避开 .rdata 末尾天空龙三祭品变量 0x5EAF00/0x5EAF04 与 .text 日志写入标志 0x5D9FC0。
EXT_SEC_RVA = 0x65E000
EXT_SEC_VA = 0x400000 + EXT_SEC_RVA
EXT_SEC_SIZE = 0x1000
HELP_STUB_VA = EXT_SEC_VA
SHOW_KOOKA_VA = EXT_SEC_VA + 0x200
IS_LBUT_DOWN_VA = EXT_SEC_VA + 0x300
STR_USER32_VA = EXT_SEC_VA + 0x380
STR_FUNC_VA = EXT_SEC_VA + 0x3A0
LBUT_CACHE_VA = EXT_SEC_VA + 0x3C0
LOADLIB_A_IAT = 0x5DA1D0
GETPROC_IAT = 0x5DA1C8
SLIFER_AI_T3_VA = 0x5EAF00
SLIFER_AI_SCRATCH_VA = 0x5EAF04
AI_PACK_VA = 0x5EAB80
AI_PACK_CODE = bytes.fromhex('89da89d083e001c1e004c1ea0883e20709d00d8000000089c58b4c241889c883e001c1e004c1e90883e10709c80d80000000c1e00809c58b0d00af5e0083f9ff741a89c883e001c1e004c1e90883e10709c80d80000000c1e01009c589e88b4c242031d285c90f94c252e970c6fcff')

LOG_VA = 0x5EA500
ENQ_VA = 0x5B9170
SLOT2ID_VA = 0x4022E0
SOUND_VA = 0x44EF40
ADD_HILITE_VA = 0x486CA0
DEL_HILITE_VA = 0x486CC0
ACTIVE_PLAYER = 0xA54E5C
PHASE_WORD = 0xA577FA
FIELD_BASE = 0xA55D74
FIELD_P1_BASE = 0xA55D74 + 0xD44
FIELD_ZONE_STRIDE = 0x90
HELP_ID_GLOBAL = 0x5EBEE4
CLICK_OWNER = 0xA55044
CLICK_ZONE = 0xA5504C
CLICK_BASE = 0xA55048

CLEAR_VA = 0x5EA69F   # 利用 0x5EA69F~0x5EA700 的 97B 填充空洞
KEEP_VA = 0x5EA7CC    # 利用 0x5EA7CA~0x5EA800 的 54B 填充空洞
START_VA = 0
SEL_VA = 0
MAIN_VA = 0
_stub_len = 0


def asm(code, va):
    ks = Ks(KS_ARCH_X86, KS_MODE_32)
    enc, _ = ks.asm(code, va)
    return bytes(enc)


def hl_add_code():
    return f"""
        pushfd
        pushad
        mov ebx, eax
        and ebx, 7
        mov edx, ebx
        push edx
        push 1
        call {hex(ADD_HILITE_VA)}
        add esp, 8
        popad
        popfd
        ret
    """


def hl_del_code():
    return f"""
        pushfd
        pushad
        mov ebx, eax
        and ebx, 7
        mov edx, ebx
        push edx
        push 1
        call {hex(DEL_HILITE_VA)}
        add esp, 8
        popad
        popfd
        ret
    """


def log13_code():
    return f"""
        push 0
        push 0
        push ecx
        push eax
        push 13
        call {hex(LOG_VA)}
        add esp, 20
        ret
    """



def show_kouka_code():
    # 严格按原版 0x40ABEB 的怪物效果发动动画创建流程：
    # 用 0x41CEE0 取场上卡牌视觉对象 -> 0x418B50 取真实位置描述符 ->
    # 0x450260 构造动画对象 -> 0x40C3B0/0x40C3E0 插入全局动画链表 -> 0x40C240 清理临时节点。
    return f"""
        push ebx
        push esi
        push edi
        sub esp, 0x30
        mov ebx, eax
        and ebx, 7
        imul edx, ebx, {hex(FIELD_ZONE_STRIDE)}
        movzx eax, word ptr [edx + {hex(FIELD_P1_BASE)}]
        and eax, 0xfff
        test eax, eax
        je KO_DONE
        mov dword ptr [esp+0x14], eax
        push 0
        push ebx
        push 1
        call 0x41cee0
        add esp, 0xc
        test eax, eax
        je KO_DONE
        lea edx, [esp+0x10]
        push edx
        mov ecx, eax
        call 0x418b50
        push 0x12c
        call 0x54a1d0
        add esp, 4
        test eax, eax
        je KO_DONE
        mov esi, eax
        lea edx, [esp+0x10]
        push edx
        mov eax, dword ptr [esp+0x18]
        push eax
        mov ecx, esi
        call 0x450260
        mov esi, eax
        test esi, esi
        je KO_DONE
        lea ecx, [esp]
        push 0
        push 0
        call 0x40c3b0
        mov eax, dword ptr [esp]
        lea ecx, [esp]
        call dword ptr [eax+4]
        lea ecx, [esp]
        mov dword ptr [esp+0x04], esi
        mov dword ptr [esp+0x0c], ecx
        mov dword ptr [esp+0x08], ecx
        mov edx, dword ptr [0x5f3280]
        lea edi, [edx+0x1328]
        mov ecx, dword ptr [edi+8]
        lea eax, [esp]
        push eax
        push ecx
        mov ecx, edi
        call 0x40c3e0
        lea ecx, [esp]
        call 0x40c240
    KO_DONE:
        add esp, 0x30
        pop edi
        pop esi
        pop ebx
        ret
    """

def is_lbutton_down_code():
    # 返回 eax=1 表示当前鼠标左键处于按下状态（GetAsyncKeyState(VK_LBUTTON) 最高位）。
    # 动态从已导入的 LoadLibraryA/GetProcAddress 解析 user32!GetAsyncKeyState 并缓存指针。
    return f"""
        push ebx
        push esi
        mov eax, dword ptr [{hex(LBUT_CACHE_VA)}]
        test eax, eax
        jnz LB_CALL
        push {hex(STR_USER32_VA)}
        call dword ptr [{hex(LOADLIB_A_IAT)}]
        test eax, eax
        jz LB_NO
        push {hex(STR_FUNC_VA)}
        push eax
        call dword ptr [{hex(GETPROC_IAT)}]
        test eax, eax
        jz LB_NO
        mov dword ptr [{hex(LBUT_CACHE_VA)}], eax
    LB_CALL:
        push 1
        call eax
        test ax, 0x8000
        setne al
        movzx eax, al
        pop esi
        pop ebx
        ret
    LB_NO:
        xor eax, eax
        pop esi
        pop ebx
        ret
    """


def clear_hl_code():
    return f"""
        pushfd
        pushad
        cmp dword ptr [{hex(MODE_T)}], 0
        je CH_SELS
        mov eax, dword ptr [{hex(OBZONE_T)}]
        call {hex(HL_DEL_VA)}
    CH_SELS:
        mov eax, dword ptr [{hex(SEL1_T)}]
        cmp eax, -1
        je CH_S2
        call {hex(HL_DEL_VA)}
    CH_S2:
        mov eax, dword ptr [{hex(SEL2_T)}]
        cmp eax, -1
        je CH_DONE
        call {hex(HL_DEL_VA)}
    CH_DONE:
        mov dword ptr [{hex(MODE_T)}], 0
        mov dword ptr [{hex(SEL1_T)}], -1
        mov dword ptr [{hex(SEL2_T)}], -1
        mov dword ptr [{hex(SELMARK_T)}], 0
        popad
        popfd
        ret
    """


def start_sel_code():
    return f"""
        pushfd
        pushad
        mov ebx, eax
        and ebx, 7
        mov dword ptr [{hex(MODE_T)}], 1
        mov dword ptr [{hex(SEL1_T)}], -1
        mov dword ptr [{hex(SEL2_T)}], -1
        mov dword ptr [{hex(OBZONE_T)}], ebx
        mov eax, dword ptr [{hex(PHASE_WORD)}]
        mov dword ptr [{hex(SELMARK_T)}], eax
        mov eax, ebx
        call {hex(HL_ADD_VA)}
        mov eax, ebx
        call {hex(SHOW_KOOKA_VA)}
        push 1
        call {hex(SOUND_VA)}
        add esp, 4
        mov eax, ebx
        shl eax, 8
        or eax, 1
        mov ecx, 1
        call {hex(LOG13_VA)}
        popad
        popfd
        ret
    """


def keep_sel_code():
    return f"""
        pushfd
        pushad
        mov ebx, eax
        and ebx, 7
        mov eax, ebx
        shl eax, 8
        or eax, 1
        mov ecx, 3
        call {hex(LOG13_VA)}
        popad
        popfd
        ret
    """


def sel_action_code():
    return f"""
        mov ebx, edx
        and ebx, 7
        cmp ebx, dword ptr [{hex(SEL1_T)}]
        je SEL_REJECT
        cmp ebx, dword ptr [{hex(SEL2_T)}]
        je SEL_REJECT
        cmp dword ptr [{hex(SEL1_T)}], -1
        jne SEL_SECOND

        mov dword ptr [{hex(SEL1_T)}], ebx
        mov eax, ebx
        call {hex(HL_ADD_VA)}
        push 1
        call {hex(SOUND_VA)}
        add esp, 4
        mov eax, ebx
        shl eax, 8
        or eax, 1
        mov ecx, 1
        call {hex(LOG13_VA)}
        ret

    SEL_REJECT:
        push 2
        call {hex(SOUND_VA)}
        add esp, 4
        ret

    SEL_SECOND:
        mov dword ptr [{hex(SEL2_T)}], ebx
        push 1
        call {hex(SOUND_VA)}
        add esp, 4

        push 0
        push 0
        mov edx, dword ptr [{hex(SEL2_T)}]
        shl edx, 8
        mov eax, dword ptr [{hex(SEL1_T)}]
        or edx, eax
        push edx
        mov eax, dword ptr [{hex(OBZONE_T)}]
        shl eax, 8
        or eax, 1
        push eax
        push 10
        call {hex(LOG_VA)}
        add esp, 20

        mov edi, {hex(SEL1_T)}
        mov ebx, 2
    REL_LOOP:
        mov edx, dword ptr [edi]
        mov eax, 0x8057
        push 0
        push 0
        push edx
        push eax
        call {hex(ENQ_VA)}
        add esp, 0x10
        mov edx, dword ptr [edi]
        mov eax, 0x8095
        push 0
        push 0
        push edx
        push eax
        call {hex(ENQ_VA)}
        add esp, 0x10
        add edi, 4
        dec ebx
        jnz REL_LOOP

        call {hex(CLEAR_VA)}

        mov edi, {hex(FIELD_BASE)}
        xor ebx, ebx
    DES_LOOP:
        imul eax, ebx, {hex(FIELD_ZONE_STRIDE)}
        lea ebp, [edi+eax]
        movzx eax, word ptr [ebp]
        and eax, 0xfff
        jz DES_NEXT
        cmp eax, 0xfff
        je DES_NEXT
        movzx edx, word ptr [ebp+2]
        mov ecx, edx
        shr ecx, 14
        and ecx, 1
        and edx, 1
        xor ecx, edx
        cmp ecx, 0
        setne cl
        movzx ecx, cl
        add ecx, 2
        mov eax, 0x79
        push ecx
        push 1
        push ebx
        push eax
        call {hex(ENQ_VA)}
        add esp, 0x10
    DES_NEXT:
        inc ebx
        cmp ebx, 5
        jl DES_LOOP

        push 1
        call {hex(SOUND_VA)}
        add esp, 4
        ret
    """


def main_code():
    return f"""
        pushfd
        pushad

        mov esi, dword ptr [esp+4]
        and esi, 0xfff
        mov ebx, dword ptr [esp+16]
        and ebx, 0x1f
        mov edx, dword ptr [esp+20]
        shr edx, 15
        and edx, 1
        mov ebp, edx

        push esi
        call {hex(SLOT2ID_VA)}
        add esp, 4
        and eax, 0xffff
        cmp eax, {hex(OBELISK_INT_ID)}
        je OBELISK_PATH

        cmp dword ptr [{hex(MODE_T)}], 0
        je passthrough
        cmp ebp, 1
        jne passthrough
        cmp ebx, 5
        jae passthrough
        movzx eax, byte ptr [{hex(ACTIVE_PLAYER)}]
        and eax, 1
        cmp eax, 1
        jne SEL_CLEAR
        mov eax, dword ptr [{hex(PHASE_WORD)}]
        cmp eax, dword ptr [{hex(SELMARK_T)}]
        jne SEL_CLEAR
        movzx eax, byte ptr [{hex(PHASE_WORD)}]
        shr al, 1
        and al, 7
        cmp al, 2
        je SEL_PATH
        cmp al, 4
        jne SEL_CLEAR
    SEL_PATH:
        imul eax, ebx, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [eax + {hex(FIELD_P1_BASE)}]
        movzx eax, word ptr [edi]
        and eax, 0xfff
        jz passthrough
        cmp eax, 0xfff
        je passthrough
        mov edx, ebx
        call {hex(SEL_VA)}
        jmp RET_SKIP

    SEL_CLEAR:
        call {hex(CLEAR_VA)}
        jmp passthrough

    OBELISK_PATH:
        cmp ebp, 1
        jne passthrough
        movzx eax, byte ptr [{hex(ACTIVE_PLAYER)}]
        and eax, 1
        cmp eax, 1
        jne OB_CLEAR
        cmp ebx, 5
        jae passthrough
        movzx eax, byte ptr [{hex(PHASE_WORD)}]
        shr al, 1
        and al, 7
        cmp al, 2
        je OB_PHASE_OK
        cmp al, 4
        jne OB_CLEAR
    OB_PHASE_OK:
        imul eax, ebx, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [eax + {hex(FIELD_P1_BASE)}]
        movzx eax, word ptr [edi]
        and eax, 0xfff
        cmp eax, esi
        jne passthrough
        test byte ptr [edi+6], 2
        jz passthrough

        mov eax, ebx
        cmp dword ptr [{hex(MODE_T)}], 0
        je OB_START
        call {hex(KEEP_VA)}
        jmp RET_SKIP
    OB_START:
        call {hex(START_VA)}
        jmp RET_SKIP

    OB_CLEAR:
        cmp dword ptr [{hex(MODE_T)}], 0
        je passthrough
        call {hex(CLEAR_VA)}
        jmp passthrough

    passthrough:
        popad
        popfd
        or edx, 0x7f
        push edx
        call {hex(ENQ_VA)}
        add esp, 0x10
        jmp {hex(RETURN_AFTER_ENQ)}

    RET_SKIP:
        popad
        popfd
        add esp, 0x0c
        pop ebp
        pop edi
        pop esi
        mov eax, 1
        pop ebx
        add esp, 8
        ret
    """


def help_hook_code():
    return f"""
        pushfd
        pushad
        mov eax, dword ptr [esp+40]
        cmp eax, 4
        jne HELP_ORIG
        call {hex(IS_LBUT_DOWN_VA)}
        test eax, eax
        jz HELP_ORIG
        movzx eax, byte ptr [{hex(ACTIVE_PLAYER)}]
        and eax, 1
        cmp eax, 1
        jne HELP_ORIG
        movzx eax, byte ptr [{hex(PHASE_WORD)}]
        shr al, 1
        and al, 7
        cmp al, 2
        je HELP_PHASE_OK
        cmp al, 4
        jne HELP_ORIG
    HELP_PHASE_OK:
        mov eax, dword ptr [{hex(CLICK_OWNER)}]
        and eax, 1
        cmp eax, 1
        jne HELP_ORIG
        cmp dword ptr [{hex(CLICK_BASE)}], 0
        jne HELP_ORIG
        mov ebp, dword ptr [{hex(CLICK_ZONE)}]
        and ebp, 7
        cmp ebp, 5
        jae HELP_ORIG
        imul ecx, ebp, {hex(FIELD_ZONE_STRIDE)}
        lea ecx, [ecx + {hex(FIELD_P1_BASE)}]
        movzx ebx, word ptr [ecx]
        and ebx, 0xfff
        jz HELP_ORIG
        cmp ebx, 0xfff
        je HELP_ORIG
        push ebx
        call {hex(SLOT2ID_VA)}
        add esp, 4
        and eax, 0xffff
        cmp eax, {hex(OBELISK_INT_ID)}
        je HELP_OBELISK

        cmp dword ptr [{hex(MODE_T)}], 0
        je HELP_ORIG
        mov eax, dword ptr [{hex(PHASE_WORD)}]
        cmp eax, dword ptr [{hex(SELMARK_T)}]
        jne HELP_OTHER_CLEAR
        mov edx, ebp
        call {hex(SEL_VA)}
        jmp HELP_SUPPRESS

    HELP_OTHER_CLEAR:
        call {hex(CLEAR_VA)}
        jmp HELP_ORIG

    HELP_OBELISK:
        mov eax, dword ptr [{hex(PHASE_WORD)}]
        cmp dword ptr [{hex(MODE_T)}], 0
        je HELP_OB_START
        cmp eax, dword ptr [{hex(SELMARK_T)}]
        je HELP_OB_KEEP
        call {hex(CLEAR_VA)}
    HELP_OB_START:
        mov eax, ebp
        call {hex(START_VA)}
        jmp HELP_SUPPRESS

    HELP_OB_KEEP:
        mov eax, ebp
        call {hex(KEEP_VA)}
        jmp HELP_SUPPRESS

    HELP_SUPPRESS:
        popad
        popfd
        mov dword ptr [{hex(HELP_ID_GLOBAL)}], 0
        mov eax, dword ptr [esp+4]
        ret

    HELP_ORIG:
        popad
        popfd
        mov eax, dword ptr [esp+4]
        mov dword ptr [{hex(HELP_ID_GLOBAL)}], eax
        ret
    """


def build_blob():
    global START_VA, KEEP_VA, SEL_VA, MAIN_VA, _stub_len
    clear = asm(clear_hl_code(), CLEAR_VA)
    assert CLEAR_VA + len(clear) <= 0x5EA700, hex(CLEAR_VA + len(clear))
    START_VA = CAVE_VA
    start = asm(start_sel_code(), START_VA)
    SEL_VA = (START_VA + len(start) + 15) & ~15
    sel = asm(sel_action_code(), SEL_VA)
    MAIN_VA = (SEL_VA + len(sel) + 15) & ~15
    main = asm(main_code(), MAIN_VA)
    total_code_end = MAIN_VA + len(main)
    assert total_code_end <= SLIFER_AI_T3_VA, (hex(total_code_end), hex(SLIFER_AI_T3_VA))
    assert total_code_end <= CAVE_END_VA, (hex(total_code_end), hex(CAVE_END_VA))
    image = bytearray(CAVE_MAX)
    for va, code in ((START_VA, start),
                     (SEL_VA, sel), (MAIN_VA, main)):
        off = va - CAVE_VA
        image[off:off + len(code)] = code
    _stub_len = total_code_end - CAVE_VA

    keep = asm(keep_sel_code(), KEEP_VA)
    assert KEEP_VA + len(keep) <= 0x5EA800, hex(KEEP_VA + len(keep))
    ha = asm(hl_add_code(), HL_ADD_VA)
    hd = asm(hl_del_code(), HL_DEL_VA)
    lg = asm(log13_code(), LOG13_VA)
    assert HL_ADD_VA + len(ha) <= HL_DEL_VA, (len(ha),)
    assert HL_DEL_VA + len(hd) <= LOG13_VA, (hex(HL_DEL_VA + len(hd)),)
    assert LOG13_VA + len(lg) <= 0x5EAB80, (hex(LOG13_VA + len(lg)),)
    help_code = asm(help_hook_code(), HELP_STUB_VA)
    assert HELP_STUB_VA + len(help_code) <= SHOW_KOOKA_VA, (len(help_code), hex(SHOW_KOOKA_VA))
    sk = asm(show_kouka_code(), SHOW_KOOKA_VA)
    assert SHOW_KOOKA_VA + len(sk) <= IS_LBUT_DOWN_VA, (len(sk),)
    lb = asm(is_lbutton_down_code(), IS_LBUT_DOWN_VA)
    assert IS_LBUT_DOWN_VA + len(lb) <= STR_USER32_VA, (len(lb), hex(IS_LBUT_DOWN_VA + len(lb)))
    assert len(b'user32.dll\x00') <= STR_FUNC_VA - STR_USER32_VA
    assert len(b'GetAsyncKeyState\x00') <= LBUT_CACHE_VA - STR_FUNC_VA
    assert LBUT_CACHE_VA + 4 <= EXT_SEC_VA + EXT_SEC_SIZE
    return bytes(image), ha, hd, clear, lg, keep, sk, help_code, lb


def build_hook():
    return b'\xe9' + struct.pack('<i', MAIN_VA - (HOOK_VA + 5))


def build_help_hook():
    return b'\xe9' + struct.pack('<i', HELP_STUB_VA - (HELP_HOOK_VA + 5))


def ensure_ext_section(data):
    """确保 exe 有 .obk 段（VA 0x65E000, RVA 0x25E000），返回该段在文件中的偏移。"""
    e_lfanew = struct.unpack_from('<I', data, 0x3C)[0]
    if bytes(data[e_lfanew:e_lfanew + 4]) != b'PE\x00\x00':
        raise RuntimeError('bad PE header')
    num = struct.unpack_from('<H', data, e_lfanew + 6)[0]
    opt_size = struct.unpack_from('<H', data, e_lfanew + 20)[0]
    opt = e_lfanew + 24
    sec_tab = opt + opt_size
    for i in range(num):
        off = sec_tab + i * 40
        nm = bytes(data[off:off + 8]).rstrip(b'\x00')
        if nm == b'.obk':
            va = struct.unpack_from('<I', data, off + 12)[0]
            raw_ptr = struct.unpack_from('<I', data, off + 20)[0]
            raw_size = struct.unpack_from('<I', data, off + 16)[0]
            if va != EXT_SEC_RVA or raw_size < EXT_SEC_SIZE:
                raise RuntimeError(f'existing .obk mismatch va={va:#x} raw={raw_size:#x}')
            if len(data) < raw_ptr + raw_size:
                data.extend(b'\x00' * (raw_ptr + raw_size - len(data)))
            return raw_ptr
    size_of_image = struct.unpack_from('<I', data, opt + 56)[0]
    new_va = (size_of_image + 0xFFF) & ~0xFFF
    if new_va != EXT_SEC_RVA:
        raise RuntimeError(f'unexpected free RVA {new_va:#x} (want {EXT_SEC_RVA:#x})')
    raw_ptr = (len(data) + 0x1FF) & ~0x1FF
    if len(data) < raw_ptr + EXT_SEC_SIZE:
        data.extend(b'\x00' * (raw_ptr + EXT_SEC_SIZE - len(data)))
    hdr = bytearray(40)
    hdr[0:8] = b'.obk\x00\x00\x00\x00'
    struct.pack_into('<I', hdr, 8, EXT_SEC_SIZE)     # VirtualSize
    struct.pack_into('<I', hdr, 12, EXT_SEC_RVA)     # VirtualAddress
    struct.pack_into('<I', hdr, 16, EXT_SEC_SIZE)    # SizeOfRawData
    struct.pack_into('<I', hdr, 20, raw_ptr)         # PointerToRawData
    struct.pack_into('<I', hdr, 36, 0xE0000020)      # CODE|EXECUTE|READ|WRITE
    off = sec_tab + num * 40
    data[off:off + 40] = hdr
    struct.pack_into('<H', data, e_lfanew + 6, num + 1)
    struct.pack_into('<I', data, opt + 56, new_va + EXT_SEC_SIZE)
    return raw_ptr


def apply_patch(data):
    blob, ha, hd, clear, lg, keep, sk, help_code, lb = build_blob()
    hook = build_hook()
    hhook = build_help_hook()

    if bytes(data[OLD_HOOK_OFF:OLD_HOOK_OFF + 5]) != OLD_HOOK_ORIG:
        data[OLD_HOOK_OFF:OLD_HOOK_OFF + 5] = OLD_HOOK_ORIG

    cur = bytes(data[HOOK_OFF:HOOK_OFF + 5])
    if cur != HOOK_ORIG:
        if cur[0] == 0xE9 and CAVE_VA <= 0x400000 + HOOK_OFF + 5 + struct.unpack_from('<i', cur, 1)[0] < CAVE_END_VA:
            pass
        else:
            raise RuntimeError(f"main hook site unexpected {cur.hex()}")

    hcur = bytes(data[HELP_HOOK_OFF:HELP_HOOK_OFF + len(HELP_HOOK_ORIG)])
    if hcur != HELP_HOOK_ORIG:
        if hcur[0] == 0xE9:
            htarget = 0x400000 + HELP_HOOK_OFF + 5 + struct.unpack_from('<i', hcur, 1)[0]
            if not (CAVE_VA <= htarget < CAVE_END_VA or htarget == HELP_STUB_VA):
                raise RuntimeError(f"help hook site unexpected {hcur.hex()} -> {htarget:#x}")
        else:
            raise RuntimeError(f"help hook site unexpected {hcur.hex()}")

    # 清掉旧版动画位置 0x5D9F80~0x5D9FC4（恢复天空龙 LOG_WRITTEN=0 与空洞填充）
    data[0x1D9F80:0x1D9FC4] = b'\x00' * 0x44
    data[CAVE_VA - 0x400000:CAVE_END_VA - 0x400000] = b'\x00' * CAVE_MAX
    data[CAVE_VA - 0x400000:CAVE_VA - 0x400000 + len(blob)] = blob
    # 恢复天空龙三祭品 AI 暂存变量（新巨神兵代码不得占用 0x5EAF00~0x5EAF0F）
    struct.pack_into('<I', data, SLIFER_AI_T3_VA - 0x400000, 0xFFFFFFFF)
    data[SLIFER_AI_SCRATCH_VA - 0x400000:SLIFER_AI_SCRATCH_VA - 0x400000 + 12] = b'\x00' * 12
    data[HL_ADD_VA - 0x400000:HL_ADD_VA - 0x400000 + len(ha)] = ha
    data[HL_DEL_VA - 0x400000:HL_DEL_VA - 0x400000 + len(hd)] = hd
    data[LOG13_VA - 0x400000:LOG13_VA - 0x400000 + len(lg)] = lg
    data[CLEAR_VA - 0x400000:CLEAR_VA - 0x400000 + len(clear)] = clear
    data[KEEP_VA - 0x400000:KEEP_VA - 0x400000 + len(keep)] = keep
    data[AI_PACK_VA - 0x400000:AI_PACK_VA - 0x400000 + len(AI_PACK_CODE)] = AI_PACK_CODE
    struct.pack_into('<IIIII', data, MODE_T - 0x400000, 0, 0xffffffff, 0xffffffff, 0, 0)

    raw = ensure_ext_section(data)
    ext = bytearray(EXT_SEC_SIZE)
    ext[0:len(help_code)] = help_code
    ext[SHOW_KOOKA_VA - EXT_SEC_VA:SHOW_KOOKA_VA - EXT_SEC_VA + len(sk)] = sk
    ext[IS_LBUT_DOWN_VA - EXT_SEC_VA:IS_LBUT_DOWN_VA - EXT_SEC_VA + len(lb)] = lb
    u32 = b'user32.dll\x00'
    fn = b'GetAsyncKeyState\x00'
    ext[STR_USER32_VA - EXT_SEC_VA:STR_USER32_VA - EXT_SEC_VA + len(u32)] = u32
    ext[STR_FUNC_VA - EXT_SEC_VA:STR_FUNC_VA - EXT_SEC_VA + len(fn)] = fn
    data[raw:raw + EXT_SEC_SIZE] = ext

    data[HOOK_OFF:HOOK_OFF + 5] = hook
    data[HELP_HOOK_OFF:HELP_HOOK_OFF + len(HELP_HOOK_ORIG)] = hhook + b'\x90' * (len(HELP_HOOK_ORIG) - len(hhook))
    return _stub_len


def patch_file(path):
    data = bytearray(open(path, 'rb').read())
    n = apply_patch(data)
    try:
        with open(path, 'wb') as f:
            f.write(data)
    except PermissionError:
        bak = path + '.running'
        if os.path.exists(bak):
            try:
                os.remove(bak)
            except PermissionError:
                bak = path + '.running2'
        os.rename(path, bak)
        with open(path, 'wb') as f:
            f.write(data)
    return n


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
        if pe.szExeFile.lower() == 'joey_pc_cn.exe':
            pids.append(pe.th32ProcessID)
        ok = k32.Process32NextW(snap, ctypes.byref(pe))
    k32.CloseHandle(snap)

    blob, ha, hd, clear, lg, keep, sk, help_code, lb = build_blob(); hook = build_hook(); hhook = build_help_hook()
    ext = bytearray(EXT_SEC_SIZE)
    ext[0:len(help_code)] = help_code
    ext[SHOW_KOOKA_VA - EXT_SEC_VA:SHOW_KOOKA_VA - EXT_SEC_VA + len(sk)] = sk
    ext[IS_LBUT_DOWN_VA - EXT_SEC_VA:IS_LBUT_DOWN_VA - EXT_SEC_VA + len(lb)] = lb
    u32 = b'user32.dll\x00'; fn = b'GetAsyncKeyState\x00'
    ext[STR_USER32_VA - EXT_SEC_VA:STR_USER32_VA - EXT_SEC_VA + len(u32)] = u32
    ext[STR_FUNC_VA - EXT_SEC_VA:STR_FUNC_VA - EXT_SEC_VA + len(fn)] = fn
    done = False
    for pid in pids:
        h = k32.OpenProcess(0x1F0FFF, False, pid)
        if not h:
            print(f'[LIVE] pid {pid}: OpenProcess failed err={k32.GetLastError()}'); continue
        try:
            mods = (wt.HMODULE * 1024)(); needed = wt.DWORD()
            if not psapi.EnumProcessModules(h, ctypes.byref(mods), ctypes.sizeof(mods), ctypes.byref(needed)):
                print(f'[LIVE] pid {pid}: EnumProcessModules failed'); continue
            base = mods[0]
            old = wt.DWORD(); w = ctypes.c_size_t(0)
            probe = ctypes.create_string_buffer(1)
            if not k32.ReadProcessMemory(h, ctypes.c_void_p(base + EXT_SEC_RVA), probe, 1, ctypes.byref(w)):
                print(f'[LIVE] pid {pid}: .obk 新段未映射（需重启游戏加载新 exe），跳过在线补丁')
                continue

            def wp(off, data):
                k32.VirtualProtectEx(h, ctypes.c_void_p(base + off), len(data), 0x40, ctypes.byref(old))
                okw = k32.WriteProcessMemory(h, ctypes.c_void_p(base + off), data, len(data), ctypes.byref(w))
                return bool(okw) and w.value == len(data)

            if not wp(EXT_SEC_RVA, bytes(ext)):
                print(f'[LIVE] pid {pid}: write .obk failed err={k32.GetLastError()}'); continue
            if not wp(OLD_HOOK_OFF, OLD_HOOK_ORIG):
                print(f'[LIVE] pid {pid}: restore old hook failed'); continue
            if not wp(0x1D9F80, b'\x00' * 0x44):
                print(f'[LIVE] pid {pid}: clear old show_kouka failed'); continue
            if not wp(CAVE_VA - 0x400000, b'\x00' * CAVE_MAX):
                print(f'[LIVE] pid {pid}: clear cave failed'); continue
            if not wp(CAVE_VA - 0x400000, blob):
                print(f'[LIVE] pid {pid}: write stub failed err={k32.GetLastError()}'); continue
            if not wp(SLIFER_AI_T3_VA - 0x400000, struct.pack('<I', 0xFFFFFFFF)):
                print(f'[LIVE] pid {pid}: restore ai_t3 failed'); continue
            if not wp(SLIFER_AI_SCRATCH_VA - 0x400000, b'\x00' * 12):
                print(f'[LIVE] pid {pid}: clear ai_scratch failed'); continue
            if not wp(HL_ADD_VA - 0x400000, ha):
                print(f'[LIVE] pid {pid}: write hl_add failed err={k32.GetLastError()}'); continue
            if not wp(HL_DEL_VA - 0x400000, hd):
                print(f'[LIVE] pid {pid}: write hl_del failed err={k32.GetLastError()}'); continue
            if not wp(LOG13_VA - 0x400000, lg):
                print(f'[LIVE] pid {pid}: write log13 failed err={k32.GetLastError()}'); continue
            if not wp(CLEAR_VA - 0x400000, clear):
                print(f'[LIVE] pid {pid}: write clear_hl failed err={k32.GetLastError()}'); continue
            if not wp(KEEP_VA - 0x400000, keep):
                print(f'[LIVE] pid {pid}: write keep_sel failed err={k32.GetLastError()}'); continue
            if not wp(AI_PACK_VA - 0x400000, AI_PACK_CODE):
                print(f'[LIVE] pid {pid}: restore ai_pack failed err={k32.GetLastError()}'); continue
            vars_blob = struct.pack('<IIIII', 0, 0xffffffff, 0xffffffff, 0, 0)
            wp(MODE_T - 0x400000, vars_blob)
            if not wp(HELP_HOOK_OFF, hhook + b'\x90' * (len(HELP_HOOK_ORIG) - len(hhook))):
                print(f'[LIVE] pid {pid}: write help hook failed err={k32.GetLastError()}'); continue
            if not wp(HOOK_OFF, hook):
                print(f'[LIVE] pid {pid}: write main hook failed err={k32.GetLastError()}'); continue
            k32.FlushInstructionCache(h, ctypes.c_void_p(base + CAVE_VA - 0x400000), CAVE_MAX)
            k32.FlushInstructionCache(h, ctypes.c_void_p(base + CLEAR_VA - 0x400000), 0x100)
            k32.FlushInstructionCache(h, ctypes.c_void_p(base + KEEP_VA - 0x400000), 0x40)
            k32.FlushInstructionCache(h, ctypes.c_void_p(base + HL_ADD_VA - 0x400000), 0xd0)
            k32.FlushInstructionCache(h, ctypes.c_void_p(base + EXT_SEC_RVA), EXT_SEC_SIZE)
            k32.FlushInstructionCache(h, ctypes.c_void_p(base + HELP_HOOK_OFF), len(HELP_HOOK_ORIG))
            print(f'[LIVE] pid {pid}: patched base={base:#x} clear={CLEAR_VA:#x} start={START_VA:#x} keep={KEEP_VA:#x} sel={SEL_VA:#x} main={MAIN_VA:#x} help={HELP_STUB_VA:#x} show={SHOW_KOOKA_VA:#x} code={_stub_len}B')
            done = True
        finally:
            k32.CloseHandle(h)
    return done


def main():
    blob, ha, hd, clear, lg, keep, sk, help_code, lb = build_blob()
    print(f"cave={CAVE_VA:#x} clear={CLEAR_VA:#x} start={START_VA:#x} keep={KEEP_VA:#x} sel={SEL_VA:#x} main={MAIN_VA:#x} help={HELP_STUB_VA:#x} code={_stub_len}B limit={CAVE_MAX}B")
    print(f"clear={CLEAR_VA:#x}+{len(clear)} keep={KEEP_VA:#x}+{len(keep)} hl_add={HL_ADD_VA:#x}+{len(ha)} hl_del={HL_DEL_VA:#x}+{len(hd)} log13={LOG13_VA:#x}+{len(lg)} help={HELP_STUB_VA:#x}+{len(help_code)} show_kouka={SHOW_KOOKA_VA:#x}+{len(sk)} lbutton={IS_LBUT_DOWN_VA:#x}+{len(lb)}")
    print(f"main_hook={build_hook().hex()} help_hook={build_help_hook().hex()}")
    for g in GAMES:
        p = os.path.join(ROOT, g, 'joey_pc_cn.exe')
        try:
            n = patch_file(p)
            print(f"[OK] {g}: patched code={n}B")
        except Exception as e:
            print(f"[ERR] {g}: {type(e).__name__}: {e}")
    live_patch_running()


if __name__ == '__main__':
    main()
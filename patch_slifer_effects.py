"""
天空龙 完整效果补丁（Power of Chaos 20th Anniversary）：
1) 召雷弹（触发式）：
   - 表侧放置入口 0x408163、通用上场入口 0x56868E、通用场上放置 0x568765
   - 不挂钩翻转表侧 0x407F19：避免战斗翻开/翻转召唤时召雷弹抢先破坏，导致翻转效果无法发动
   - 对方场上表侧天空龙(2515)在场时，新表侧怪兽按表示形式记录命中：
     攻击表示 => 攻-2000，守备表示 => 守-2000；扣到 <=0 真正破坏并送去墓地
   - 破坏动作改走 121 号动作（电子壶式爆炸破坏动画 + 送墓 + 触发怪兽自身送墓脚本，如三眼怪检索）
2) 魔法·陷阱取对象免疫：
   - 挂钩 4 个通用目标合法性检查函数（0x59dc50 单目标 / 0x59dca0 双方计数 /
     0x59dd20 单方计数 / 0x59dd90 存在性检查）
   - 主动卡为魔法(7)/陷阱(8) 且候选目标是场上表侧天空龙(2515) 时判为非法/不计数
"""
import struct, os, glob, shutil
from keystone import Ks, KS_ARCH_X86, KS_MODE_32

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]
SLIFER_ID = 2515
OBELISK_ID = 1910
TABLE = 0x5D9F00

TRIG_OFF = 0x8163           # 0x408163, 6 bytes: 66 a1 60 5d a5 00
TRIG_ORIG = bytes.fromhex("66a1605da500")
TRIG2_OFF = 0x16868E        # 0x56868E, 6 bytes: 8b 8d 00 5e a5 00
TRIG2_ORIG = bytes.fromhex("8b8d005ea500")
TRIG3_OFF = 0x168765        # 0x568765, 5 bytes: 8b 02 c1 e8 0c
TRIG3_ORIG = bytes.fromhex("8b02c1e80c")
EPI_OFF = 0x16F27F
EPI_ORIG = bytes.fromhex("5f5e5d5b83c430c3")   # pop edi;pop esi;pop ebp;pop ebx;add esp,30;ret
FLIP_OFF = 0x7F19           # 0x407F19, 6 bytes: 66 a1 60 5d a5 00
FLIP_ORIG = bytes.fromhex("66a1605da500")

# 目标合法性检查函数钩子
H1_OFF = 0x19DC50           # 0x59DC50, 5 bytes: 56 8b 74 24 08
H1_ORIG = bytes.fromhex("568b742408")
H2_OFF = 0x19DCDC           # 0x59DCDC, 19 bytes (循环内 f2 调用+计数)
H2_ORIG = bytes.fromhex("8af30bd65255ffd783c40885c07404ff442410")
H3_OFF = 0x19DD56           # 0x59DD56, 21 bytes
H3_ORIG = bytes.fromhex("33d28af30bd75255ffd683c40885c07404ff442410")
H4_OFF = 0x19DDF6           # 0x59DDF6, 17 bytes
H4_ORIG = bytes.fromhex("33c98aeb0bce5155ffd783c40885c075d1")

CAVE_OFF = 0x1D9A75
CAVE_VA = 0x400000 + CAVE_OFF
STUB1_VA = 0x5D9A75
STUB2_VA = 0x5D9B00
STUB3_VA = 0x5D9B20
CHECK_VA = 0x5D9B40
R_VA = 0x5D9CB0
STUB4_VA = 0x5D9E20

# .rdata 末尾零填充区 (VA 0x5EA300..0x5EB000)，需给 .rdata 加可写可执行属性
CAVE2_OFF = 0x1EA300
BLOCK_VA = 0x5EA300
H1_VA = 0x5EA3A0
H2_VA = 0x5EA400
H3_VA = 0x5EA450
H4_VA = 0x5EA4A0
# 运行日志：动作入队 0x5B9170 入口、AI 选怪返回 0x5AF439、CHECK/R/BLOCK 命中事件
LOG_VA = 0x5EA500
ENQ_VA = 0x5EA5C0
AILOG_VA = 0x5EA600
ENQ_OFF = 0x1B9170
ENQ_ORIG = bytes.fromhex("a15c4ea500")
AILOG_OFF = 0x1AF439
AILOG_ORIG = bytes.fromhex("5f5e5d5bc3")
# 启动标记日志（PE 入口 0x5C5E58 前 5 字节 55 8b ec 6a ff）
ENTRY_OFF = 0x1C5E58
ENTRY_ORIG = bytes.fromhex("558bec6aff")
BOOT_VA = 0x5EA700
# 动作111（0x6F，脚本破坏/爆炸动作）空指针防崩：0x4062B2 处 7 字节
# 8b c8 (mov ecx,eax) / e8 97 28 01 00 (call 0x418b50)
ACT111_OFF = 0x62B2
ACT111_ORIG = bytes.fromhex("8bc8e897280100")
ACT111_VA = 0x5EA780
# 三祭品支持：天空龙(槽951=0x3B7)/巨神兵(槽1108=0x454) 需要3只祭品
UI_FINAL_HOOK_VA = 0x5EA800      # UI 状态收尾：2祭品→第3祭品选择状态14
UI_STATE14_VA = 0x5EA880         # UI 第3祭品点击选择处理
AI_BRANCH_VA = 0x5EAA00          # AI 等级>6 召唤分支：神之卡选3祭品
AI_PACK_VA = 0x5EAB80            # AI 祭品打包：补上第3个祭品字节
AI_T3_VA = 0x5EAF00              # AI 第3祭品临时暂存(-1=无)
AI_SCRATCH_VA = 0x5EAF04         # AI 第3祭品去重扫描临时变量(owner/zone/candidate)
UI_FINAL_OFF = 0x19E74A
UI_FINAL_ORIG = bytes.fromhex("8a0d0878a500")
STATE1_EPI_OFF = 0x19E3EB      # 状态1自动选2只祭品后的收尾（同样需转状态14选第3只）
STATE1_EPI_ORIG = bytes.fromhex("a00878a500")
AI_BRANCH_OFF = 0x1B7049
AI_BRANCH_ORIG = bytes.fromhex("0f87d4000000")
AI_PACK_OFF = 0x1B7227
AI_PACK_ORIG = bytes.fromhex("8b4c24208b442418")
UI_TABLE_SLOT27_OFF = 0x19FCA8   # 0x59FCA8: 未用状态表项 -> 指向状态14处理
# 巨神兵卡号碰撞修复：原版 0x402740 对 card_id==0x776(1910 巨神兵) 硬编码返回 3(仪式怪兽类型)，
# 导致手牌点击巨神兵被当成仪式怪兽、弹 help14“尚未满足特殊召唤条件”。把 0x402758 的 je 0x4027a5
# (74 4b) 改成 nop nop，使其走正常效果怪兽判定(返回1)，可正常3祭品召唤。
TYPE_FIX_OFF = 0x2758
TYPE_FIX_ORIG = bytes.fromhex("744b")
TYPE_FIX_NEW = bytes.fromhex("9090")
LOG_PATH_VA = 0x5D9ABF   # 原 0x5D9F40 让给巨神兵选择框；此处 64B 正好放下日志路径
LOG_WRITTEN_VA = 0x5D9FC0
LOG_PATH = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_runtime.log"

def asm(code, va):
    ks = Ks(KS_ARCH_X86, KS_MODE_32)
    enc, _ = ks.asm(code, va)
    return bytes(enc)

def build():
    stub1 = asm(f"""
        mov ax, word ptr [0xA55D60]
        push 1
        push 1
        push ebx
        mov word ptr [edi+4], ax
        inc word ptr [0xA55D60]
        pushad
        call {hex(CHECK_VA)}
        popad
        jmp 0x408179
    """, STUB1_VA)
    stub2 = asm(f"""
        pushad
        xor edx, edx
        mov eax, esi
        mov ecx, 0xD44
        div ecx
        mov esi, eax
        call {hex(CHECK_VA)}
        popad
        mov ecx, dword ptr [ebp+0xA55E00]
        jmp 0x568694
    """, STUB2_VA)
    stub3 = asm(f"""
        pushad
        mov eax, ebp
        and eax, 1
        mov edi, esi
        mov esi, eax
        call {hex(CHECK_VA)}
        popad
        mov eax, dword ptr [edx]
        shr eax, 0xc
        jmp 0x56876A
    """, STUB3_VA)
    stub4 = asm(f"""
        pushad
        call {hex(CHECK_VA)}
        popad
        mov ax, word ptr [0xA55D60]
        jmp 0x407F1F
    """, STUB4_VA)
    check = asm(f"""
        pushad
        cmp ebx, 5
        jae C_done
        movzx eax, word ptr [edi]
        and eax, 0xfff
        jz C_done
        cmp eax, 0xfff
        je C_done
        push eax
        call 0x4022E0
        add esp, 4
        and eax, 0xffff
        cmp eax, {SLIFER_ID}
        je C_done
        test byte ptr [edi+6], 2
        jz C_done
        mov edx, esi
        xor edx, 1
        imul edx, edx, 0xD44
        add edx, 0xA55D74
        mov ecx, 5
    C_loop:
        movzx eax, word ptr [edx]
        and eax, 0xfff
        jz C_next
        cmp eax, 0xfff
        je C_next
        test byte ptr [edx+6], 2
        jz C_next
        push ecx
        push edx
        push eax
        call 0x4022E0
        add esp, 4
        pop edx
        pop ecx
        and eax, 0xffff
        cmp eax, {SLIFER_ID}
        je C_found
    C_next:
        add edx, 0x90
        dec ecx
        jnz C_loop
        jmp C_done
    C_found:
        movzx eax, word ptr [edi]
        and eax, 0xfff
        movzx ecx, word ptr [edi+4]
        shl ecx, 12
        or eax, ecx
        test byte ptr [edi+6], 1
        jz C_atk
        or eax, 0x20000000
        jmp C_store
    C_atk:
        or eax, 0x10000000
    C_store:
        mov ecx, esi
        imul ecx, ecx, 5
        add ecx, ebx
        mov dword ptr [{TABLE} + ecx*4], eax
        mov edx, esi
        shl edx, 8
        or edx, ebx
        push edx
        push eax
        push 0
        push 0
        push 3
        call {hex(LOG_VA)}
        add esp, 20
    C_done:
        popad
        ret
    """, CHECK_VA)
    r = asm(f"""
        pushad
        movzx eax, word ptr [ebp]
        and eax, 0xfff
        jz R_done
        cmp eax, 0xfff
        je R_done
        mov ecx, dword ptr [esp+0x68]
        cmp ecx, 5
        jae R_done
        mov edx, dword ptr [esp+0x64]
        and edx, 1
        imul esi, edx, 0xD44
        imul ecx, ecx, 0x90
        add esi, ecx
        add esi, 0xA55D74
        movzx ecx, word ptr [esi]
        and ecx, 0xfff
        cmp ecx, eax
        jne R_done
        test byte ptr [esi+6], 2
        jz R_done
        imul edx, edx, 5
        mov ecx, dword ptr [esp+0x68]
        add edx, ecx
        mov edi, dword ptr [{TABLE} + edx*4]
        mov ecx, edi
        and ecx, 0xfff
        cmp ecx, eax
        jne R_done
        movzx eax, word ptr [esi+4]
        mov ecx, edi
        shr ecx, 12
        and ecx, 0xffff
        cmp ecx, eax
        jne R_done
        test edi, 0x40000000
        jnz R_done
        test edi, 0x10000000
        jz R_def
        sub dword ptr [ebp+4], 2000
        cmp dword ptr [ebp+4], 0
        jg R_def
        mov dword ptr [ebp+4], 0
        jmp R_destroy
    R_def:
        test edi, 0x20000000
        jz R_done
        sub dword ptr [ebp+8], 2000
        cmp dword ptr [ebp+8], 0
        jg R_done
        mov dword ptr [ebp+8], 0
    R_destroy:
        or edi, 0x40000000
        mov dword ptr [{TABLE} + edx*4], edi
        mov edx, dword ptr [esp+0x68]
        mov eax, dword ptr [esp+0x64]
        and eax, 1
        shl eax, 8
        or edx, eax
        mov ecx, dword ptr [ebp+4]
        mov ebx, dword ptr [ebp+8]
        movzx eax, word ptr [esi]
        and eax, 0xfff
        push edx
        push ebx
        push ecx
        push eax
        push 2
        call {hex(LOG_VA)}
        add esp, 20
        mov eax, dword ptr [esp+0x64]
        and eax, 1
        movzx ecx, word ptr [esi+2]
        mov edx, ecx
        shr edx, 14
        and edx, 1
        and ecx, 1
        xor edx, ecx
        cmp edx, eax
        setne dl
        movzx edx, dl
        add edx, 2
        mov ecx, eax
        shl ecx, 15
        or ecx, 0x79
        mov edi, dword ptr [esp+0x68]
        push edx
        push 1
        push edi
        push ecx
        call 0x5B9170
        add esp, 0x10
        jmp R_done
    R_done:
        popad
        pop edi
        pop esi
        pop ebp
        pop ebx
        add esp, 0x30
        ret
    """, R_VA)
    # 共享判定：ECX=主动卡记录指针, EDX=(zone<<8)|player 候选目标 -> EAX=1 表示应屏蔽
    block = asm(f"""
        pushad
        mov dword ptr [esp+0x1c], 0
        test ecx, ecx
        jz B_out
        movzx eax, word ptr [ecx]
        and eax, 0xfff
        push eax
        call 0x402740
        add esp, 4
        cmp ax, 7
        je B_type_ok
        cmp ax, 8
        jne B_out
    B_type_ok:
        movzx eax, dl
        cmp eax, 2
        jae B_out
        movzx esi, dh
        cmp esi, 5
        jae B_out
        imul eax, eax, 0xD44
        imul esi, esi, 0x90
        add eax, esi
        lea edi, [eax + 0xA55D74]
        movzx eax, word ptr [edi]
        and eax, 0xfff
        jz B_out
        cmp eax, 0xfff
        je B_out
        test byte ptr [edi+6], 2
        jz B_out
        push eax
        call 0x4022E0
        add esp, 4
        and eax, 0xffff
        cmp eax, {SLIFER_ID}
        je B_hit
        cmp eax, {OBELISK_ID}
        jne B_out
    B_hit:
        mov dword ptr [esp+0x1c], 1
        push 0
        push 0
        push 0
        push edx
        push 5
        call {hex(LOG_VA)}
        add esp, 20
    B_out:
        popad
        ret
    """, BLOCK_VA)
    h1 = asm(f"""
        pushad
        mov ecx, dword ptr [esp+0x24]
        mov edx, dword ptr [esp+0x2c]
        and edx, 0xff
        shl edx, 8
        mov eax, dword ptr [esp+0x28]
        and eax, 0xff
        or edx, eax
        call {hex(BLOCK_VA)}
        test al, al
        jnz H1_block
        popad
        push esi
        mov esi, dword ptr [esp+8]
        jmp 0x59DC55
    H1_block:
        popad
        xor eax, eax
        ret
    """, H1_VA)
    h2 = asm(f"""
        pushad
        mov ecx, dword ptr [esp+8]
        movzx eax, byte ptr [esp+0x10]
        shl eax, 8
        mov edx, dword ptr [esp+4]
        and edx, 0xff
        or edx, eax
        call {hex(BLOCK_VA)}
        test al, al
        jnz H2_block
        popad
        xor edx, edx
        mov dh, bl
        or edx, esi
        push edx
        push ebp
        call edi
        add esp, 8
        test eax, eax
        je 0x59DCEF
        inc dword ptr [esp+0x10]
        jmp 0x59DCEF
    H2_block:
        popad
        jmp 0x59DCEF
    """, H2_VA)
    h3 = asm(f"""
        pushad
        mov ecx, dword ptr [esp+8]
        movzx eax, byte ptr [esp+0x10]
        shl eax, 8
        mov edx, dword ptr [esp]
        and edx, 0xff
        or edx, eax
        call {hex(BLOCK_VA)}
        test al, al
        jnz H3_block
        popad
        xor edx, edx
        mov dh, bl
        or edx, edi
        push edx
        push ebp
        call esi
        add esp, 8
        test eax, eax
        je 0x59DD6B
        inc dword ptr [esp+0x10]
        jmp 0x59DD6B
    H3_block:
        popad
        jmp 0x59DD6B
    """, H3_VA)
    h4 = asm(f"""
        pushad
        mov ecx, dword ptr [esp+8]
        movzx eax, byte ptr [esp+0x10]
        shl eax, 8
        mov edx, dword ptr [esp+4]
        and edx, 0xff
        or edx, eax
        call {hex(BLOCK_VA)}
        test al, al
        jnz H4_block
        popad
        xor ecx, ecx
        mov ch, bl
        or ecx, esi
        push ecx
        push ebp
        call edi
        add esp, 8
        test eax, eax
        jne 0x59DDD8
        jmp 0x59DE07
    H4_block:
        popad
        jmp 0x59DE07
    """, H4_VA)
    log = asm(f"""
        pushad
        sub esp, 0x30
        mov dword ptr [esp], 0x31464C53
        mov eax, dword ptr [esp+0x54]
        mov dword ptr [esp+4], eax
        call dword ptr [0x5DA1E8]
        mov dword ptr [esp+8], eax
        mov eax, dword ptr [esp+0x58]
        mov dword ptr [esp+0xc], eax
        mov eax, dword ptr [esp+0x5c]
        mov dword ptr [esp+0x10], eax
        mov eax, dword ptr [esp+0x60]
        mov dword ptr [esp+0x14], eax
        mov eax, dword ptr [esp+0x64]
        mov dword ptr [esp+0x18], eax
        mov dword ptr [esp+0x1c], 0
        push 0
        push 0x80
        push 4
        push 0
        push 1
        push 0xC0000004
        push {hex(LOG_PATH_VA)}
        call dword ptr [0x5DA190]
        cmp eax, -1
        je L_done
        mov ebx, eax
        push 2
        push 0
        push 0
        push ebx
        call dword ptr [0x5DA19C]
        mov esi, esp
        push 0
        push {hex(LOG_WRITTEN_VA)}
        push 0x20
        push esi
        push ebx
        call dword ptr [0x5DA06C]
        push ebx
        call dword ptr [0x5DA1C0]
    L_done:
        add esp, 0x30
        popad
        ret
    """, LOG_VA)
    enq = asm(f"""
        pushad
        mov ecx, dword ptr [esp+0x24]
        mov edx, dword ptr [esp+0x28]
        mov esi, dword ptr [esp+0x2c]
        mov edi, dword ptr [esp+0x30]
        push edi
        push esi
        push edx
        push ecx
        push 1
        call {hex(LOG_VA)}
        add esp, 20
        popad
        mov eax, dword ptr [0xA54E5C]
        jmp 0x5B9175
    """, ENQ_VA)
    ailog = asm(f"""
        pushad
        mov eax, dword ptr [esp+0x1c]
        mov ecx, dword ptr [esp+0x24]
        mov edx, dword ptr [esp+0x28]
        mov ebx, dword ptr [esp+0x30]
        push ebx
        push edx
        push ecx
        push eax
        push 4
        call {hex(LOG_VA)}
        add esp, 20
        popad
        pop edi
        pop esi
        pop ebp
        pop ebx
        ret
    """, AILOG_VA)
    boot = asm(f"""
        pushfd
        pushad
        push 0
        push 0
        push 0
        push 0
        push 9
        call {hex(LOG_VA)}
        add esp, 20
        popad
        popfd
        push ebp
        mov ebp, esp
        push -1
        jmp 0x5C5E5D
    """, BOOT_VA)
    act111 = asm(f"""
        test eax, eax
        jz A_abort
        mov ecx, eax
        call 0x418B50
        jmp 0x4062B9
    A_abort:
        pushad
        movzx eax, word ptr [0xA550A0]
        movzx ecx, word ptr [0xA550A2]
        movzx edx, word ptr [0xA550A6]
        mov esi, dword ptr [0xA550A4]
        push edx
        push esi
        push ecx
        push eax
        push 6
        call {hex(LOG_VA)}
        add esp, 20
        popad
        add esp, 4
        and byte ptr [0xA558AD], 0xbf
        jmp 0x4063D6
    """, ACT111_VA)
    # UI 状态收尾钩子：神之卡(天空龙/巨神兵)选满2个祭品后先进入状态14选第3个，其余照旧进入状态15
    ui_final_hook = asm(f"""
        mov cl, byte ptr [0xA57808]
        movzx ecx, cl
        mov edx, dword ptr [0xA55080]
        mov eax, edx
        shr eax, 0x18
        and eax, 0x0e
        cmp eax, 6
        jne UFH_15
        mov ax, word ptr [0xA57802]
        cmp ax, 0x3B7
        je UFH_14
        cmp ax, 0x454
        je UFH_14
    UFH_15:
        or ch, 0x0f
        jmp UFH_done
    UFH_14:
        or ch, 0x0e
    UFH_done:
        pop edi
        pop esi
        pop ebp
        mov word ptr [0xA57808], cx
        xor eax, eax
        pop ebx
        add esp, 0x234
        ret
    """, UI_FINAL_HOOK_VA)
    # UI 状态14：点击选择第3只祭品（逻辑仿状态5，区分已有两只祭品，写入第3祭品位 bit27/zone22-24/owner30）
    ui_state14 = asm(f"""
        mov ax, word ptr [0xA57802]
        cmp ax, 0x3B7
        je U14_go
        cmp ax, 0x454
        je U14_go
        jmp 0x59EB6A
    U14_go:
        mov eax, dword ptr [0xA54E54]
        test eax, 0x102
        je U14_wait
        call 0x486D20
        jmp 0x59E635
    U14_wait:
        push 0xF000F0
        call 0x5AA440
        add esp, 4
        test eax, eax
        je U14_fail
        mov dx, word ptr [0xA5780A]
        mov eax, dword ptr [0xA5504C]
        mov ecx, dword ptr [0xA55044]
        push eax
        shr edx, 8
        and edx, 1
        push ecx
        push edx
        call 0x56A0D0
        add esp, 0xc
        test eax, eax
        jne U14_valid
        mov eax, dword ptr [esp+0x24C]
        test eax, eax
        je U14_fail
        mov dx, word ptr [0xA5780A]
        mov eax, dword ptr [0xA5504C]
        mov ecx, dword ptr [0xA55044]
        push eax
        shr edx, 8
        and edx, 1
        push ecx
        push edx
        call 0x56A140
        add esp, 0xc
        test eax, eax
        je U14_fail
    U14_valid:
        mov eax, dword ptr [0xA55080]
        mov ecx, eax
        shr ecx, 0x1c
        and ecx, 1
        mov edx, dword ptr [0xA55044]
        and edx, 1
        cmp ecx, edx
        jne U14_chk2
        mov ecx, eax
        shr ecx, 0x10
        and ecx, 7
        mov edx, dword ptr [0xA5504C]
        and edx, 7
        cmp ecx, edx
        je U14_fail
    U14_chk2:
        mov ecx, eax
        shr ecx, 0x1d
        and ecx, 1
        mov edx, dword ptr [0xA55044]
        and edx, 1
        cmp ecx, edx
        jne U14_apply
        mov ecx, eax
        shr ecx, 0x13
        and ecx, 7
        mov edx, dword ptr [0xA5504C]
        and edx, 7
        cmp ecx, edx
        je U14_fail
    U14_apply:
        call 0x5AA480
        test eax, eax
        je U14_fail
        push 1
        call 0x44EF40
        mov ecx, dword ptr [0xA5504C]
        mov edx, dword ptr [0xA55048]
        mov eax, dword ptr [0xA55044]
        add edx, ecx
        push edx
        push eax
        call 0x486CA0
        mov ecx, dword ptr [0xA55044]
        mov edx, dword ptr [0xA5504C]
        mov eax, dword ptr [0xA55080]
        and ecx, 1
        shl ecx, 0x08
        and edx, 7
        and eax, 0xB63FFFFF
        or ecx, edx
        or cl, 0x20
        shl ecx, 0x16
        or ecx, eax
        mov dword ptr [0xA55080], ecx
        add esp, 0xc
        jmp 0x59E74A
    U14_fail:
        jmp 0x59EB73
    """, UI_STATE14_VA)
    # AI 等级>6 祭品选择分支钩子：非神之卡照旧2只，神之卡选3只(失败安全返回)
    ai_branch = asm(f"""
        cmp eax, 6
        ja AIB_high
        jmp 0x5B704F
    AIB_high:
        cmp di, 0x3B7
        je AIB_god
        cmp di, 0x454
        je AIB_god
        mov dword ptr [{AI_T3_VA}], -1
        jmp 0x5B7123
    AIB_god:
        push 0
        push edi
        push -1
        push esi
        call 0x5AECE0
        add esp, 0x10
        mov ebx, eax
        cmp eax, -1
        je 0x5B7279
        push 0
        push edi
        push ebx
        push esi
        call 0x5AECE0
        add esp, 0x10
        cmp eax, -1
        je 0x5B7279
        mov dword ptr [esp+0x18], eax
        mov dword ptr [{AI_T3_VA}], -1
        push 0
        push edi
        push eax
        push esi
        call 0x5AECE0
        add esp, 0x10
        cmp eax, -1
        je 0x5B7279
        cmp eax, ebx
        je AIB_scan
        cmp eax, dword ptr [esp+0x18]
        je AIB_scan
        jmp AIB_have3
    AIB_scan:
        mov eax, ebx
        and eax, 0xff
        mov dword ptr [{AI_SCRATCH_VA}], eax
        mov dword ptr [{AI_SCRATCH_VA+4}], 0
    AIB_loop:
        mov ecx, dword ptr [{AI_SCRATCH_VA+4}]
        cmp ecx, 5
        jge 0x5B7279
        mov eax, dword ptr [{AI_SCRATCH_VA}]
        and eax, 1
        imul eax, eax, 0xD44
        imul edx, ecx, 0x90
        add eax, edx
        movzx edx, word ptr [eax + 0xA55D74]
        and edx, 0xFFF
        je AIB_next
        mov eax, ecx
        shl eax, 8
        or eax, dword ptr [{AI_SCRATCH_VA}]
        cmp eax, ebx
        je AIB_next
        cmp eax, dword ptr [esp+0x18]
        je AIB_next
        mov dword ptr [{AI_SCRATCH_VA+8}], eax
        push ecx
        push dword ptr [{AI_SCRATCH_VA}]
        push esi
        call 0x56A0D0
        add esp, 0x0C
        test eax, eax
        je AIB_next
        mov eax, dword ptr [{AI_SCRATCH_VA+8}]
        jmp AIB_have3
    AIB_next:
        inc dword ptr [{AI_SCRATCH_VA+4}]
        jmp AIB_loop
    AIB_have3:
        mov dword ptr [{AI_T3_VA}], eax
        mov eax, dword ptr [esp+0x18]
        jmp 0x5B7159
    """, AI_BRANCH_VA)
    # AI 祭品打包钩子：按 0x5AD740 原生3字节祭品格式打包(byte0=t1,byte1=t2,byte2=t3)
    ai_pack = asm(f"""
        mov edx, ebx
        mov eax, edx
        and eax, 1
        shl eax, 4
        shr edx, 8
        and edx, 7
        or eax, edx
        or eax, 0x80
        mov ebp, eax
        mov ecx, dword ptr [esp+0x18]
        mov eax, ecx
        and eax, 1
        shl eax, 4
        shr ecx, 8
        and ecx, 7
        or eax, ecx
        or eax, 0x80
        shl eax, 8
        or ebp, eax
        mov ecx, dword ptr [{AI_T3_VA}]
        cmp ecx, -1
        je AIP_no3
        mov eax, ecx
        and eax, 1
        shl eax, 4
        shr ecx, 8
        and ecx, 7
        or eax, ecx
        or eax, 0x80
        shl eax, 16
        or ebp, eax
    AIP_no3:
        mov eax, ebp
        mov ecx, dword ptr [esp+0x20]
        xor edx, edx
        test ecx, ecx
        sete dl
        push edx
        jmp 0x5B725F
    """, AI_PACK_VA)
    return (stub1, stub2, stub3, stub4, check, r, block, h1, h2, h3, h4,
            log, enq, ailog, boot, act111,
            ui_final_hook, ui_state14, ai_branch, ai_pack)

HOOKS = [
    (TRIG_OFF, TRIG_ORIG, STUB1_VA),
    (TRIG2_OFF, TRIG2_ORIG, STUB2_VA),
    (TRIG3_OFF, TRIG3_ORIG, STUB3_VA),
    (EPI_OFF, EPI_ORIG, R_VA),
    (STATE1_EPI_OFF, STATE1_EPI_ORIG, UI_FINAL_HOOK_VA),
    (H1_OFF, H1_ORIG, H1_VA),
    (H2_OFF, H2_ORIG, H2_VA),
    (H3_OFF, H3_ORIG, H3_VA),
    (H4_OFF, H4_ORIG, H4_VA),
    (ENQ_OFF, ENQ_ORIG, ENQ_VA),
    (AILOG_OFF, AILOG_ORIG, AILOG_VA),
    (ACT111_OFF, ACT111_ORIG, ACT111_VA),
    (ENTRY_OFF, ENTRY_ORIG, BOOT_VA),
    (UI_FINAL_OFF, UI_FINAL_ORIG, UI_FINAL_HOOK_VA),
    (AI_BRANCH_OFF, AI_BRANCH_ORIG, AI_BRANCH_VA),
    (AI_PACK_OFF, AI_PACK_ORIG, AI_PACK_VA),
]

def patch_exe(path):
    data = bytearray(open(path, 'rb').read())
    if len(data) < CAVE_OFF + 0x600:
        print("  length skip", os.path.basename(path)); return
    (stub1, stub2, stub3, stub4, check, r, block, h1, h2, h3, h4,
     log, enq, ailog, boot, act111,
     ui_final_hook, ui_state14, ai_branch, ai_pack) = build()
    assert STUB1_VA + len(stub1) <= STUB2_VA
    assert STUB2_VA + len(stub2) <= STUB3_VA
    assert STUB3_VA + len(stub3) <= CHECK_VA, hex(STUB3_VA + len(stub3))
    assert CHECK_VA + len(check) <= R_VA, hex(CHECK_VA + len(check))
    assert R_VA + len(r) <= STUB4_VA, hex(R_VA + len(r))
    assert STUB4_VA + len(stub4) <= TABLE, hex(STUB4_VA + len(stub4))
    assert BLOCK_VA + len(block) <= H1_VA
    assert H1_VA + len(h1) <= H2_VA
    assert H2_VA + len(h2) <= H3_VA
    assert H3_VA + len(h3) <= H4_VA
    assert H4_VA + len(h4) <= LOG_VA
    assert LOG_VA + len(log) <= ENQ_VA
    assert ENQ_VA + len(enq) <= AILOG_VA
    assert AILOG_VA + len(ailog) <= BOOT_VA, hex(AILOG_VA + len(ailog))
    assert BOOT_VA + len(boot) <= ACT111_VA, hex(BOOT_VA + len(boot))
    assert ACT111_VA + len(act111) <= UI_FINAL_HOOK_VA, hex(ACT111_VA + len(act111))
    assert UI_FINAL_HOOK_VA + len(ui_final_hook) <= UI_STATE14_VA, hex(UI_FINAL_HOOK_VA + len(ui_final_hook))
    assert UI_STATE14_VA + len(ui_state14) <= AI_BRANCH_VA, hex(UI_STATE14_VA + len(ui_state14))
    assert AI_BRANCH_VA + len(ai_branch) <= AI_PACK_VA, hex(AI_BRANCH_VA + len(ai_branch))
    assert AI_PACK_VA + len(ai_pack) <= 0x5EB000, hex(AI_PACK_VA + len(ai_pack))
    assert LOG_PATH_VA + len(LOG_PATH.encode('ascii')) + 1 <= 0x5D9FC0
    for off, orig, va in HOOKS:
        cur = bytes(data[off:off+len(orig)])
        if cur != orig and cur[0] != 0xE9:
            raise AssertionError(f"{path} hook @{hex(0x400000+off)} bytes: {cur.hex()}")
    cur_type_fix = bytes(data[TYPE_FIX_OFF:TYPE_FIX_OFF+len(TYPE_FIX_ORIG)])
    if cur_type_fix not in (TYPE_FIX_ORIG, TYPE_FIX_NEW):
        raise AssertionError(f"{path} type fix @0x402758 bytes: {cur_type_fix.hex()}")
    if not os.path.exists(path + ".bak"):
        shutil.copy2(path, path + ".bak")
    # clear cave 0x1D9A75..0x1DA000 and .rdata slack 0x5EA300..0x5EB000
    data[CAVE_OFF:0x1DA000] = b'\x00' * (0x1DA000 - CAVE_OFF)
    data[CAVE2_OFF:0x1EB000] = b'\x00' * (0x1EB000 - CAVE2_OFF)
    # 恢复翻转表侧原始字节（旧补丁曾挂钩此处，会导致翻转效果被召雷弹打断）
    data[FLIP_OFF:FLIP_OFF+len(FLIP_ORIG)] = FLIP_ORIG
    for off, orig, va in HOOKS:
        rel = va - (0x400000 + off + 5)
        data[off:off+len(orig)] = b'\xE9' + struct.pack('<i', rel) + b'\x90' * (len(orig) - 5)
    for va, blob in ((STUB1_VA, stub1), (STUB2_VA, stub2), (STUB3_VA, stub3),
                     (STUB4_VA, stub4), (CHECK_VA, check), (R_VA, r),
                     (BLOCK_VA, block), (H1_VA, h1), (H2_VA, h2), (H3_VA, h3), (H4_VA, h4),
                     (LOG_VA, log), (ENQ_VA, enq), (AILOG_VA, ailog),
                     (BOOT_VA, boot), (ACT111_VA, act111),
                     (UI_FINAL_HOOK_VA, ui_final_hook), (UI_STATE14_VA, ui_state14),
                     (AI_BRANCH_VA, ai_branch), (AI_PACK_VA, ai_pack)):
        data[va-0x400000:va-0x400000+len(blob)] = blob
    # 状态14跳转表槽位27 -> UI状态14处理
    data[UI_TABLE_SLOT27_OFF:UI_TABLE_SLOT27_OFF+4] = struct.pack('<I', UI_STATE14_VA)
    # 巨神兵(1910) 不再被 0x402740 误判为仪式怪兽(type3)
    data[TYPE_FIX_OFF:TYPE_FIX_OFF+len(TYPE_FIX_NEW)] = TYPE_FIX_NEW
    # AI第3祭品暂存默认-1
    data[AI_T3_VA-0x400000:AI_T3_VA-0x400000+4] = struct.pack('<I', 0xFFFFFFFF)
    data[TABLE-0x400000:TABLE-0x400000+40] = b'\x00' * 40
    pth = LOG_PATH.encode('ascii') + b'\x00'
    data[LOG_PATH_VA-0x400000:LOG_PATH_VA-0x400000+len(pth)] = pth
    data[LOG_WRITTEN_VA-0x400000:LOG_WRITTEN_VA-0x400000+4] = b'\x00' * 4
    # make .text writable, .rdata writable+executable
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    nsec = struct.unpack_from('<H', data, pe+6)[0]
    opt = struct.unpack_from('<H', data, pe+20)[0]
    so = pe + 24 + opt
    for i in range(nsec):
        nm = bytes(data[so:so+8])
        if nm.startswith(b'.text'):
            ch = struct.unpack_from('<I', data, so+36)[0]
            struct.pack_into('<I', data, so+36, ch | 0x80000000)
        elif nm.startswith(b'.rdata'):
            ch = struct.unpack_from('<I', data, so+36)[0]
            struct.pack_into('<I', data, so+36, ch | 0x80000000 | 0x20000000)
        so += 40
    try:
        open(path, 'wb').write(data)
    except PermissionError:
        print(f"  {os.path.basename(path)}: 被占用（游戏运行中），稍后再打"); return
    print(f"  {os.path.basename(path)}: 已打天空龙完整效果补丁（召雷弹爆炸送墓+魔陷取对象免疫）")

if __name__ == '__main__':
    parts = build()
    names = ["stub1","stub2","stub3","stub4","check","R","block","h1","h2","h3","h4",
             "log","enq","ailog","boot","act111",
             "ui_final_hook","ui_state14","ai_branch","ai_pack"]
    print("sizes", ", ".join(f"{n}={len(p)}" for n, p in zip(names, parts)))
    print("check end", hex(CHECK_VA+len(parts[4])), "R end", hex(R_VA+len(parts[5])),
          "stub4 end", hex(STUB4_VA+len(parts[3])), "H4 end", hex(H4_VA+len(parts[10])),
          "ailog end", hex(AILOG_VA+len(parts[13])),
          "boot end", hex(BOOT_VA+len(parts[14])), "act111 end", hex(ACT111_VA+len(parts[15])),
          "ui_hook end", hex(UI_FINAL_HOOK_VA+len(parts[16])),
          "state14 end", hex(UI_STATE14_VA+len(parts[17])),
          "ai_branch end", hex(AI_BRANCH_VA+len(parts[18])),
          "ai_pack end", hex(AI_PACK_VA+len(parts[19])))
    for g in GAMES:
        print("==", g)
        for p in sorted(glob.glob(os.path.join(ROOT, g, "*.exe"))):
            patch_exe(p)
    print("done")
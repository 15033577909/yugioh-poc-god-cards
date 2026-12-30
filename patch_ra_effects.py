"""
太阳神的翼神龙（原作版）效果补丁
- 增加翼神龙(卡号 0x778/1912，槽位1110)的3祭品 UI/AI 支持
- 魔陷取对象免疫：0x5EA300 改跳转到扩展 BLOCK2，原天空龙/巨神兵判定基础上加入 1912
- 召唤数值：玩家选第3只祭品时捕获3只祭品原本攻/守合计；战斗伤害计算钩子(0x56F27F)对翼神龙套用
- 神之火焰：自己主要阶段真实左键点击场上翼神龙 -> 与巨神兵相同的单击等待 + 原生选择框
  是：LP>=1000 且对方有表侧怪兽时进入选对象(原生发动动画+光圈)，再点对方怪兽 -> 支付1000LP 并行 0x79 破坏送墓
  否：走原生 0x807F 变更表示形式
- 所有新代码放入 .obk 段空闲区 0xA5E400~0xA5FFFF，不覆盖巨神兵/天空龙已有代码
"""
import os, struct, shutil
from keystone import Ks, KS_ARCH_X86, KS_MODE_32

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]

EXT_SEC_RVA = 0x65E000
EXT_SEC_VA = 0xA5E000
EXT_SEC_SIZE = 0x1000
OBK_ALLOC_SIZE = 0x2000  # .obk 扩到 8KB：第二页 0xA5F000..0xA60000 放新代码/提示文本

# 已有函数/变量
SHOW_KOOKA_VA = 0xA5E200
IS_LBUT_DOWN_VA = 0xA5E300
TRAP_LOOKUP_VA = EXT_SEC_VA + 0x345
TRAP_GOD_VA = 0x5EA308  # 复用旧 BLOCK 钩子后面的废弃函数体（0x5EA305..0x5EA3A0 为空闲）
HELP_STUB_OLD_VA = 0xA5E000
HL_ADD_VA = 0x5EAB20
HL_DEL_VA = 0x5EAB40
LOG13_VA = 0x5EAB60
LOG_VA = 0x5EA500
ENQ_VA = 0x5B9170
SOUND_VA = 0x44EF40
SLOT2ID_VA = 0x4022E0
MAIN_OBELISK_VA = 0x5EAD90
CAVE_START_VA = 0x5EABF0
CAVE_CLEAR_VA = 0x5EA69F
OB_SEL_VA = 0x5EAC60
OB_KEEP_VA = 0x5EA7CC
BLOCK_OLD_VA = 0x5EA300
H1_VA = 0x5EA3A0
# 三幻神效果发动闪光标识：天空龙命中时用原生动画，巨神兵结算时补一次闪光
SKY_FLASH_HELPER_VA = 0x5EA3D5      # H1 函数(0x5EA3A0+0x35)之后、H2(0x5EA400)之前的 43B 空洞
SKY_FLASH_CALL_VA = 0x5D9C08        # 天空龙 CHECK 的 C_store：原 mov edx,esi; shl edx,8
OB_FIRE_FX_VA = 0x5D9E20            # 已废弃的旧 STUB4 代码洞（0x5D9E20..0x5D9E3F）
OB_FIRE_CALL_VA = 0x5EACBB          # 巨神兵选满2祭品后的原 call SOUND_VA

ACTIVE_PLAYER = 0xA54E5C
PHASE_WORD = 0xA577FA
FIELD_BASE = 0xA55D74
FIELD_P1_BASE = 0xA56AB8
FIELD_ZONE_STRIDE = 0x90
FIELD_OWNER_STRIDE = 0xD44
CLICK_OWNER = 0xA55044
CLICK_BASE = 0xA55048
CLICK_ZONE = 0xA5504C
HELP_ID_GLOBAL = 0x5EBEE4
PACK_SEL = 0xA55080
CARD_SEL_A57802 = 0xA57802
LP_P1 = 0xA56AA8
RA_ID = 0x778
RA_SLOT = 0x456

# 钩子点
HELP_HOOK_OFF = 0x5E240; HELP_HOOK_VA = 0x400000 + HELP_HOOK_OFF
MAIN_HOOK_OFF = 0x1752F3; MAIN_HOOK_VA = 0x400000 + MAIN_HOOK_OFF
R_HOOK_OFF = 0x16F27F; R_HOOK_VA = 0x400000 + R_HOOK_OFF
PLACE_OFF = 0x168765; PLACE_VA_HOOK = 0x400000 + PLACE_OFF
UI_FINAL_VA = 0x5EA800
UI_STATE14_VA = 0x5EA880
AI_BRANCH_VA = EXT_SEC_VA + 0x978
AI_BRANCH_HOOK_OFF = 0x1B7049
AI_BRANCH_HOOK_VA = 0x400000 + AI_BRANCH_HOOK_OFF
AI_PACK_VA = 0x5EAB80
HL_ADD_CODE = bytes.fromhex("9c6089c383e3078b154850a50001da526a01e869c1e9ff83c408619dc3")
HL_DEL_CODE = bytes.fromhex("9c6089c383e3078b154850a50001da526a01e869c1e9ff83c408619dc3")

# .obk 新布局（必须避开旧代码洞 0x5EA600 的 AI 日志桩和 0x5EA780 的怪兽召唤检查跳板）
BLOCK2_VA = EXT_SEC_VA + 0x400
CLEAR_RA_VA = EXT_SEC_VA + 0x4B0
VARS_VA = EXT_SEC_VA + 0x500
RA_MODE = VARS_VA + 0x00
RA_ZONE = VARS_VA + 0x04
RA_MARK = VARS_VA + 0x08
RA_ATAK = VARS_VA + 0x0C
RA_ADEV = VARS_VA + 0x10
RA_ACTIVE = VARS_VA + 0x14
RA_OWNER = VARS_VA + 0x18
RA_NORMAL = VARS_VA + 0x1C
REVIVED_MASK = VARS_VA + 0x20
RA_MOUSE_PREV = VARS_VA + 0x24
TRAP_GUARD = VARS_VA + 0x28
PROMPT_CARD = VARS_VA + 0x2C  # 0=巨神兵 1=翼神龙（共用 OB_PEND 待判定/原生选择框状态）
# 巨神兵单击/双击判定状态（放在 OB_ANYHELP 与 BLOCK2 之间 12 字节空隙）
OB_PEND_FRAME = EXT_SEC_VA + 0x3F4   # 0=没有待判定的单击；>0=剩余帧数
OB_PEND_ZONE = EXT_SEC_VA + 0x3F8
OB_IDLE_CNT = EXT_SEC_VA + 0x3FC
OB_DOUBLE_FRAMES = 18
RA_AUTO_FRAMES = 24
OB_IDLE_LIMIT = 600
POLL_VA = 0x5EAF20
# 巨神兵选择祭品期间，点击本回合翻转/不能变表示形式的怪兽时，游戏会使用 help04 之外的提示编号；
# 旧帮助钩子只认 help04，导致直接弹出“不能改变攻击或防守状态”。用 .obk 0x3D0 小桩把这些点击也导向旧钩子。
OB_MODE_T = 0x5EA850
OB_SELMARK_T = 0x5EA860
OB_ANYHELP_VA = EXT_SEC_VA + 0x3D0
OB_HELP_CONT_VA = EXT_SEC_VA + 0x00F
OB_HELP_ORIG_VA = EXT_SEC_VA + 0x112
# 0x5D9F00..0x5D9F27 是旧巨神兵/天空龙钩子使用的战斗记录数组，绝不能覆盖；
# 清掉旧版翼神龙点击入口残留；0x5D9F00..0x5D9F27 是旧钩子使用的战斗记录数组，不能写代码
RA_CLICK_A_VA = 0x5D9ED0
CLR_PEND_VA = 0x5D9F28          # 24B 空隙：清 OB_PEND 状态与 PROMPT_CARD
HAS_RA_TARGET_VA = 0x5D9ED0     # 48B 空隙：检查对方场上是否有表侧怪兽
POLL_HOOK_VA = 0x4940D0
POLL_HOOK_OFF = POLL_HOOK_VA - 0x400000
CAPTURE_VA = EXT_SEC_VA + 0x530
START_RA_VA = EXT_SEC_VA + 0x610
KEEP_RA_VA = EXT_SEC_VA + 0x670
FIRE_RA_VA = EXT_SEC_VA + 0x690
SPECIAL_HELPER_VA = EXT_SEC_VA + 0x728
# R2 数值钩子搬到第二页尾部的空闲区，给对手翼神龙也留出分支空间（旧 0x7C8 位置已满）
R2_VA = EXT_SEC_VA + 0x1B80
RA_CAP2_VA = EXT_SEC_VA + 0x7C0   # 0xA5E7C0..0xA5E978 空闲区，避开 0xA5FA80 的 overlay 字符串
# 对手(owner=0)通常召唤翼神龙的祭品合计，以及双方通用的祭品释放捕获状态
RA2_ATAK = EXT_SEC_VA + 0x1F10
RA2_ADEV = RA2_ATAK + 4
RA2_ACTIVE = RA2_ATAK + 8
RA2_NORMAL = RA2_ATAK + 12
RA_PEND_OWNER = RA2_ATAK + 16
RA_PEND_COUNT = RA2_ATAK + 20
RA_PEND_ATAK = RA2_ATAK + 24
RA_PEND_ADEV = RA2_ATAK + 28
AI_BRANCH_VA = EXT_SEC_VA + 0x978
HELP_NEW_VA = EXT_SEC_VA + 0xAA0
END_HELPER_VA = EXT_SEC_VA + 0xC60
# 主点击分发改放到旧巨神兵 main_code 的代码洞 0x5EAD90（旧 main 不再使用）；
# .obk 原 MAIN_DISP 槽位 0xA5EDA0 腾出来放每帧巨神兵/翼神龙单击/超时处理。
MAIN_DISP_VA = EXT_SEC_VA + 0x1500
OB_TICK_VA = EXT_SEC_VA + 0x1200
# OB_TICK 之后（原 RA_DISPATCH/间隙 0xA5EE20..0xA5EE7F）放原生框选择结果处理：
PROMPT_YES_VA = EXT_SEC_VA + 0x1300   # 是：巨神兵选祭品 / 翼神龙检查 LP 与目标后进入神之火焰 / 复活提升攻防
PROMPT_NO_VA = EXT_SEC_VA + 0xE6A     # 否：原生 0x807F 变更表示形式
PLACE_RA_VA = EXT_SEC_VA + 0xD9D
# 放到 .text 0x5D9FC4..0x5DA000 的 60B 尾部空洞（LOG_WRITTEN 0x5D9FC0..0x5D9FC4 之后），
# 不再碰 .obk 0xA5E300 的 IS_LBUT_DOWN 函数，也不覆盖天空龙 AI_BRANCH。
OB_HELP_PENDING_VA = 0x5D9FC4
OB_HELP_PENDING0_VA = EXT_SEC_VA + 0x4E9  # 旧巨神兵 help04 入口：先置 PROMPT_CARD=0 再进 OB_HELP_PENDING
ENQ_WRAP_VA = EXT_SEC_VA + 0x1F30
# 巨神兵/翼神龙点击后弹出的原生选择框（与左轮手枪龙/时间魔术师相同的游戏内对话框）
# 放在 .text 0x5D9F40..0x5D9FB1（原日志路径搬走后的空位，避开旧陷阱桩与 LOG_WRITTEN 0x5D9FC0）
OB_CHOICE_VA = 0x5D9F40
# 原生选择框显示中的每帧处理函数（搬到 .obk 第二页，避开 .text 96B 空洞上限）
OB_PROMPT_TICK_VA = EXT_SEC_VA + 0x1380
# 原生对话框文字放在攻击无效旧桩(0x5D9C54..0x5D9C54)后的空洞，避开 AI 免疫目标筛选旧桩
OB_PROMPT_TEXT_VA = 0x5D9C54
OB_PROMPT_TEXT = (
    "@3发动@0@2欧贝利斯克的巨神兵@0的效果吗？\n\n"
    "　　@3是@0：发动效果\n"
    "　　@2否@0：变更表示形式"
)
# 翼神龙原生选择框文字放在原 RA_CLICK 槽位 0xA5EFB4..0xA5F000（76B，避开 ENQ_WRAP 与 PLACE_RA）
RA_PROMPT_TEXT_VA = EXT_SEC_VA + 0xFB4
RA_PROMPT_TEXT = (
    "@3发动@0@2翼神龙@0的效果？\n"
    "@3是@0：神之火焰（支付1000LP）\n"
    "@2否@0：变更状态"
)
# 翼神龙被任何效果特殊召唤后：攻/守初始为 0，先让玩家选「把生命值支付到100提升攻防 / 其他效果」
RA_REVIVED = EXT_SEC_VA + 0x10C0
RA_REVIVE_TEXT_VA = EXT_SEC_VA + 0x1100
RA_REVIVE_PROMPT_TEXT = (
    "@2翼神龙@0特殊召唤成功\n"
    "是否把生命值支付到100？\n"
    "@3是@0：支付并提升攻防\n"
    "@2否@0：其他效果"
)
RA_BOOST_VA = EXT_SEC_VA + 0x1050
# 9星 CPU 卡组池新增第7套 9003（由 tiankonglong.ydc 转成 CPU_9003.ydc）
CPU_9003_STR_VA = EXT_SEC_VA + 0x10D0
CPU_9003_STR = b"9003\x00\x00\x00\x00"
TRAP_FILTER_VA = EXT_SEC_VA + 0x11E
HUD_SYNC_VA = EXT_SEC_VA + 0x2BE
# 扣血动画 helper 搬到 .obk 第二页，绝不覆盖 0xA5E380 的 user32.dll/GetAsyncKeyState 字符串
LP_ANIM_VA = EXT_SEC_VA + 0x1000
# CPU 自动使用巨神兵「神权粉碎」：主循环轮询，条件满足时以 CPU 身份入队解放2只怪兽并破坏玩家全场
OB_AI_VARS_VA = EXT_SEC_VA + 0x16F0   # 4 dword: ARM, OBZONE, C1, C2
OB_AI_ARM = OB_AI_VARS_VA + 0x00
OB_AI_ZONE = OB_AI_VARS_VA + 0x04
OB_AI_C1 = OB_AI_VARS_VA + 0x08
OB_AI_C2 = OB_AI_VARS_VA + 0x0C
OB_AI_TICK_VA = EXT_SEC_VA + 0x1700   # 0xA5F700..0xA60000 空闲区
# 天空龙召唤过场：每次启动游戏自动拉起外置 2 秒动画播放器（slifer_summon_overlay.exe）
OVERLAY_FLAG = EXT_SEC_VA + 0x16EC
OVERLAY_LAUNCH_VA = EXT_SEC_VA + 0x1900
OVERLAY_STR_EXE = EXT_SEC_VA + 0x1A80
OVERLAY_STR_KERNEL = EXT_SEC_VA + 0x1AA0
OVERLAY_STR_WINEXEC = EXT_SEC_VA + 0x1AB0
OVERLAY_PATH_BUF = EXT_SEC_VA + 0x1E00

def asm(code, va):
    ks = Ks(KS_ARCH_X86, KS_MODE_32)
    enc, _ = ks.asm(code, va)
    return bytes(enc)

def block2_code():
    return f"""
        pushad
        mov dword ptr [esp+0x1c], 0
        test ecx, ecx
        jz B2_out
        movzx eax, word ptr [ecx]
        and eax, 0xfff
        push eax
        call 0x402740
        add esp, 4
        cmp ax, 8
        jne B2_out
    B2_type_ok:
        movzx eax, dl
        cmp eax, 2
        jae B2_out
        movzx esi, dh
        cmp esi, 5
        jae B2_out
        imul eax, eax, 0xD44
        imul esi, esi, 0x90
        add eax, esi
        lea edi, [eax + 0xA55D74]
        movzx eax, word ptr [edi]
        and eax, 0xfff
        jz B2_out
        cmp eax, 0xfff
        je B2_out
        test byte ptr [edi+6], 2
        jz B2_out
        push eax
        call 0x4022e0
        add esp, 4
        and eax, 0xffff
        cmp eax, 2515
        je B2_hit
        cmp eax, 1910
        je B2_hit
        cmp eax, 1912
        je B2_hit
        jmp B2_out
    B2_hit:
        mov dword ptr [esp+0x1c], 1
        movzx ebx, word ptr [edi]
        and ebx, 0xfff
        push 0
        push ebx
        push eax
        push edx
        push 5
        call {hex(LOG_VA)}
        add esp, 20
    B2_out:
        popad
        ret
    """

def capture_code():
    return f"""
        pushfd
        pushad
        mov dword ptr [{hex(RA_ATAK)}], 0
        mov dword ptr [{hex(RA_ADEV)}], 0
        mov ebx, dword ptr [{hex(PACK_SEL)}]
        mov eax, ebx
        shr eax, 28
        and eax, 1
        mov edx, ebx
        shr edx, 16
        and edx, 7
        call CAP_ADD
        mov eax, dword ptr [{hex(PACK_SEL)}]
        shr eax, 29
        and eax, 1
        mov edx, dword ptr [{hex(PACK_SEL)}]
        shr edx, 19
        and edx, 7
        call CAP_ADD
        mov eax, dword ptr [{hex(CLICK_OWNER)}]
        and eax, 1
        mov edx, dword ptr [{hex(CLICK_ZONE)}]
        and edx, 7
        call CAP_ADD
        mov dword ptr [{hex(RA_ACTIVE)}], 1
        mov dword ptr [{hex(RA_OWNER)}], 1
        mov dword ptr [{hex(RA_NORMAL)}], 1
        xor eax, eax
        mov dword ptr [{hex(RA_REVIVED)}], eax
        popad
        popfd
        ret
    CAP_ADD:
        pushad
        imul eax, eax, {hex(FIELD_OWNER_STRIDE)}
        imul edx, edx, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [eax + edx + {hex(FIELD_BASE)}]
        movzx esi, word ptr [edi]
        and esi, 0xfff
        test esi, esi
        jz CAP_DONE
        cmp esi, 0xfff
        je CAP_DONE
        push esi
        call 0x4027b0
        add esp, 4
        and eax, 0xffff
        add dword ptr [{hex(RA_ATAK)}], eax
        push esi
        call 0x402800
        add esp, 4
        and eax, 0xffff
        add dword ptr [{hex(RA_ADEV)}], eax
    CAP_DONE:
        popad
        ret
    """

def ra_tribute_capture_code():
    """在动作入队时捕获通常召唤翼神龙的 3 只祭品原本攻/守合计，玩家和电脑都走这里。
    入参：ecx=动作完整字(v1)，edx=参数1，esi=参数2，edi=参数3。
    通常 3 祭品召唤记录为 action=0xE6, arg1低12位=0x778, arg3=2；
    随后入队的 3 个 action=0x57 携带祭品所在 zone，此时场上怪兽尚未移除。"""
    return f"""
        pushfd
        pushad
        mov eax, ecx
        and eax, 0x7fff
        cmp eax, 0xe6
        jne RTC_RELEASE
        mov ebx, edx
        and ebx, 0xfff
        cmp ebx, {hex(RA_ID)}
        jne RTC_DONE
        cmp edi, 2
        jne RTC_DONE
        mov eax, ecx
        shr eax, 15
        and eax, 1
        mov dword ptr [{hex(RA_PEND_OWNER)}], eax
        mov dword ptr [{hex(RA_PEND_COUNT)}], 0
        mov dword ptr [{hex(RA_PEND_ATAK)}], 0
        mov dword ptr [{hex(RA_PEND_ADEV)}], 0
        jmp RTC_DONE
    RTC_RELEASE:
        cmp eax, 0x57
        jne RTC_DONE
        mov ebx, dword ptr [{hex(RA_PEND_OWNER)}]
        cmp ebx, 1
        ja RTC_DONE
        mov eax, ecx
        shr eax, 15
        and eax, 1
        cmp eax, ebx
        jne RTC_DONE
        imul eax, ebx, {hex(FIELD_OWNER_STRIDE)}
        mov edi, edx
        and edi, 7
        imul edi, edi, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [eax + edi + {hex(FIELD_BASE)}]
        movzx esi, word ptr [edi]
        and esi, 0xfff
        test esi, esi
        jz RTC_DONE
        cmp esi, 0xfff
        je RTC_DONE
        push esi
        call 0x4027b0
        add esp, 4
        and eax, 0xffff
        add dword ptr [{hex(RA_PEND_ATAK)}], eax
        push esi
        call 0x402800
        add esp, 4
        and eax, 0xffff
        add dword ptr [{hex(RA_PEND_ADEV)}], eax
        inc dword ptr [{hex(RA_PEND_COUNT)}]
        cmp dword ptr [{hex(RA_PEND_COUNT)}], 3
        jb RTC_DONE
        mov eax, dword ptr [{hex(RA_PEND_OWNER)}]
        cmp eax, 1
        jne RTC_COMMIT_OPP
        mov eax, dword ptr [{hex(RA_PEND_ATAK)}]
        mov dword ptr [{hex(RA_ATAK)}], eax
        mov eax, dword ptr [{hex(RA_PEND_ADEV)}]
        mov dword ptr [{hex(RA_ADEV)}], eax
        mov dword ptr [{hex(RA_ACTIVE)}], 1
        mov dword ptr [{hex(RA_OWNER)}], 1
        mov dword ptr [{hex(RA_NORMAL)}], 1
        mov dword ptr [{hex(RA_REVIVED)}], 0
        jmp RTC_CLEAR_PEND
    RTC_COMMIT_OPP:
        mov eax, dword ptr [{hex(RA_PEND_ATAK)}]
        mov dword ptr [{hex(RA2_ATAK)}], eax
        mov eax, dword ptr [{hex(RA_PEND_ADEV)}]
        mov dword ptr [{hex(RA2_ADEV)}], eax
        mov dword ptr [{hex(RA2_ACTIVE)}], 1
        mov dword ptr [{hex(RA2_NORMAL)}], 1
    RTC_CLEAR_PEND:
        mov dword ptr [{hex(RA_PEND_OWNER)}], -1
        mov dword ptr [{hex(RA_PEND_COUNT)}], 0
    RTC_DONE:
        popad
        popfd
        ret
    """

def r2_code():
    return f"""
        pushad
        movzx eax, word ptr [ebp]
        and eax, 0xfff
        jz R2_DONE
        cmp eax, 0xfff
        je R2_DONE
        push eax
        call {hex(SLOT2ID_VA)}
        add esp, 4
        and eax, 0xffff
        cmp eax, {hex(RA_ID)}
        jne R2_SLIFER
        mov edx, dword ptr [esp+0x64]
        and edx, 1
        jz R2_RA_OPP
        cmp dword ptr [{hex(RA_ACTIVE)}], 0
        je R2_DONE
        mov eax, dword ptr [{hex(RA_ATAK)}]
        mov dword ptr [ebp+4], eax
        mov eax, dword ptr [{hex(RA_ADEV)}]
        mov dword ptr [ebp+8], eax
        jmp R2_DONE
    R2_RA_OPP:
        cmp dword ptr [{hex(RA2_ACTIVE)}], 0
        je R2_DONE
        mov eax, dword ptr [{hex(RA2_ATAK)}]
        mov dword ptr [ebp+4], eax
        mov eax, dword ptr [{hex(RA2_ADEV)}]
        mov dword ptr [ebp+8], eax
        jmp R2_DONE
    R2_SLIFER:
        movzx eax, word ptr [ebp]
        and eax, 0xfff
        z2:
        mov ecx, dword ptr [esp+0x68]
        cmp ecx, 5
        jae R2_DONE
        mov edx, dword ptr [esp+0x64]
        and edx, 1
        imul esi, edx, 0xD44
        imul ecx, ecx, 0x90
        add esi, ecx
        add esi, 0xA55D74
        movzx ecx, word ptr [esi]
        and ecx, 0xfff
        cmp ecx, eax
        jne R2_DONE
        test byte ptr [esi+6], 2
        jz R2_DONE
        imul edx, edx, 5
        mov ecx, dword ptr [esp+0x68]
        add edx, ecx
        mov edi, dword ptr [0x5D9F00 + edx*4]
        mov ecx, edi
        and ecx, 0xfff
        cmp ecx, eax
        jne R2_DONE
        movzx eax, word ptr [esi+4]
        mov ecx, edi
        shr ecx, 12
        and ecx, 0xffff
        cmp ecx, eax
        jne R2_DONE
        test edi, 0x40000000
        jnz R2_DONE
        test edi, 0x10000000
        jz R2_SDEF
        sub dword ptr [ebp+4], 2000
        cmp dword ptr [ebp+4], 0
        jg R2_SDEF
        mov dword ptr [ebp+4], 0
        jmp R2_SDEST
    R2_SDEF:
        test edi, 0x20000000
        jz R2_DONE
        sub dword ptr [ebp+8], 2000
        cmp dword ptr [ebp+8], 0
        jg R2_DONE
        mov dword ptr [ebp+8], 0
    R2_SDEST:
        or edi, 0x40000000
        mov dword ptr [0x5D9F00 + edx*4], edi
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
        call {hex(ENQ_VA)}
        add esp, 0x10
    R2_DONE:
        popad
        pop edi
        pop esi
        pop ebp
        pop ebx
        add esp, 0x30
        ret
    """

def clear_ra_code():
    return f"""
        pushfd
        pushad
        cmp dword ptr [{hex(RA_MODE)}], 0
        je CR_DONE
        mov eax, dword ptr [{hex(RA_ZONE)}]
        and eax, 7
        call {hex(HL_DEL_VA)}
    CR_DONE:
        mov dword ptr [{hex(RA_MODE)}], 0
        mov dword ptr [{hex(RA_ZONE)}], -1
        mov dword ptr [{hex(RA_MARK)}], 0
        popad
        popfd
        ret
    """

def start_ra_code():
    return f"""
        pushfd
        pushad
        mov ebx, eax
        and ebx, 7
        call {hex(CLEAR_RA_VA)}
        mov dword ptr [{hex(RA_MODE)}], 1
        mov dword ptr [{hex(RA_ZONE)}], ebx
        mov eax, dword ptr [{hex(PHASE_WORD)}]
        mov dword ptr [{hex(RA_MARK)}], eax
        mov eax, ebx
        call {hex(HL_ADD_VA)}
        mov eax, ebx
        call {hex(SHOW_KOOKA_VA)}
        push 1
        call {hex(SOUND_VA)}
        add esp, 4
        mov eax, ebx
        shl eax, 8
        or eax, 2
        mov ecx, 1
        call {hex(LOG13_VA)}
        popad
        popfd
        ret
    """

def keep_ra_code():
    return f"""
        pushfd
        pushad
        mov eax, dword ptr [{hex(RA_ZONE)}]
        shl eax, 8
        or eax, 2
        mov ecx, 3
        call {hex(LOG13_VA)}
        popad
        popfd
        ret
    """

def fire_ra_code():
    return f"""
        pushfd
        pushad
        mov ebx, eax
        and ebx, 7
        movzx eax, word ptr [{hex(LP_P1)}]
        cmp eax, 1000
        jbe FIRE_REJECT
        sub word ptr [{hex(LP_P1)}], 1000
        call {hex(LP_ANIM_VA)}
        imul eax, ebx, {hex(FIELD_ZONE_STRIDE)}
        lea ebp, [eax + {hex(FIELD_BASE)}]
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
        push ecx
        push 1
        push ebx
        push 0x79
        call {hex(ENQ_VA)}
        add esp, 0x10
        push 0
        push 0
        push 0x200
        mov eax, ebx
        shl eax, 8
        or eax, 2
        push eax
        push 10
        call {hex(LOG_VA)}
        add esp, 20
        call {hex(CLEAR_RA_VA)}
        popad
        popfd
        ret
    FIRE_REJECT:
        push 2
        call {hex(SOUND_VA)}
        add esp, 4
        popad
        popfd
        ret
    """

def obelisk_anyhelp_code():
    """旧巨神兵帮助钩子在 helpID!=4 时跳到这里。
    选择祭品期间，只要真实左键按下，就把提示编号伪装成 help04 交回旧钩子，
    让旧钩子继续做玩家/阶段/场地/卡槽校验并调用 SEL_VA；未在选择状态时保持原样。"""
    return f"""
        cmp dword ptr [{hex(OB_MODE_T)}], 0
        je OBH_FAIL
        call {hex(IS_LBUT_DOWN_VA)}
        test eax, eax
        jz OBH_FAIL
        mov dword ptr [esp+40], 4
        jmp {hex(OB_HELP_CONT_VA)}
    OBH_FAIL:
        jmp {hex(OB_HELP_ORIG_VA)}
    """

def help_new_code():
    return f"""
        pushfd
        pushad
        cmp dword ptr [{hex(RA_MODE)}], 0
        je NH_HELP4
        movzx eax, byte ptr [{hex(ACTIVE_PLAYER)}]
        and eax, 1
        cmp eax, 1
        jne NH_RA_CLEAR_TO4
        mov eax, dword ptr [{hex(PHASE_WORD)}]
        cmp eax, dword ptr [{hex(RA_MARK)}]
        jne NH_RA_CLEAR_TO4
        call {hex(IS_LBUT_DOWN_VA)}
        test eax, eax
        jz NH_HELP4
        cmp dword ptr [{hex(CLICK_BASE)}], 0
        jne NH_HELP4
        mov ebp, dword ptr [{hex(CLICK_ZONE)}]
        and ebp, 7
        cmp ebp, 5
        jae NH_HELP4
        mov eax, dword ptr [{hex(CLICK_OWNER)}]
        and eax, 1
        test eax, eax
        jnz NH_RA_OWNCLICK
        imul ecx, ebp, {hex(FIELD_ZONE_STRIDE)}
        lea ecx, [ecx + {hex(FIELD_BASE)}]
        movzx edx, word ptr [ecx]
        and edx, 0xfff
        jz NH_HELP4
        cmp edx, 0xfff
        je NH_HELP4
        test byte ptr [ecx+6], 2
        jz NH_HELP4
        mov eax, ebp
        call {hex(FIRE_RA_VA)}
        jmp NH_SUPPRESS
    NH_RA_OWNCLICK:
        cmp ebp, dword ptr [{hex(RA_ZONE)}]
        jne NH_RA_OWNOTHER
        mov eax, ebp
        call {hex(KEEP_RA_VA)}
        jmp NH_SUPPRESS
    NH_RA_OWNOTHER:
        mov eax, dword ptr [esp+40]
        cmp eax, 4
        jne NH_HELP4
        push 2
        call {hex(SOUND_VA)}
        add esp, 4
        jmp NH_SUPPRESS
    NH_RA_CLEAR_TO4:
        call {hex(CLEAR_RA_VA)}
    NH_HELP4:
        mov eax, dword ptr [esp+40]
        cmp eax, 4
        jne NH_ORIG_STUB
        call {hex(IS_LBUT_DOWN_VA)}
        test eax, eax
        jz NH_ORIG_STUB
        movzx eax, byte ptr [{hex(ACTIVE_PLAYER)}]
        and eax, 1
        cmp eax, 1
        jne NH_ORIG_STUB
        movzx eax, byte ptr [{hex(PHASE_WORD)}]
        shr al, 1
        and al, 7
        cmp al, 2
        je NH_PHASE_OK
        cmp al, 4
        jne NH_ORIG_STUB
    NH_PHASE_OK:
        mov eax, dword ptr [{hex(CLICK_OWNER)}]
        and eax, 1
        cmp eax, 1
        jne NH_ORIG_STUB
        cmp dword ptr [{hex(CLICK_BASE)}], 0
        jne NH_ORIG_STUB
        mov ebp, dword ptr [{hex(CLICK_ZONE)}]
        and ebp, 7
        cmp ebp, 5
        jae NH_ORIG_STUB
        imul ecx, ebp, {hex(FIELD_ZONE_STRIDE)}
        lea ecx, [ecx + {hex(FIELD_P1_BASE)}]
        movzx ebx, word ptr [ecx]
        and ebx, 0xfff
        jz NH_ORIG_STUB
        cmp ebx, 0xfff
        je NH_ORIG_STUB
        test byte ptr [ecx+6], 2
        jz NH_ORIG_STUB
        push ebx
        call {hex(SLOT2ID_VA)}
        add esp, 4
        and eax, 0xffff
        cmp eax, {hex(RA_ID)}
        jne NH_ORIG_STUB
        cmp dword ptr [{hex(RA_REVIVED)}], 0
        je NH_RA_NORMAL
        cmp dword ptr [{hex(OB_PEND_FRAME)}], 0
        jne NH_SUPPRESS
        mov dword ptr [{hex(PROMPT_CARD)}], 2
        jmp NH_RA_PEND
    NH_RA_NORMAL:
        mov dword ptr [{hex(PROMPT_CARD)}], 1
    NH_RA_PEND:
        mov eax, ebp
        call {hex(OB_HELP_PENDING_VA)}
        jmp NH_SUPPRESS
    NH_SUPPRESS:
        popad
        popfd
        mov dword ptr [{hex(HELP_ID_GLOBAL)}], 0
        mov eax, dword ptr [esp+4]
        ret
    NH_ORIG_STUB:
        popad
        popfd
        jmp {hex(HELP_STUB_OLD_VA)}
    """

def main_disp_code():
    """点击入口分发（复用旧巨神兵 main_code 代码洞 0x5EAD90）：
    - 翼神龙：与巨神兵一致，单击进入短暂待判定窗口，期满没有第二击才弹原生「是/否」选择框
      （是=神之火焰选对象，否=变更表示形式）；窗口内再次点击同一格取消待发动并放行原生 0x7F。
    - 巨神兵：单击进入短暂待判定窗口，期满没有第二击才发动效果（单=效果）；
      窗口内再次点击同一格则取消待发动并放行原生 0x7F（双=转换表示形式）。
    - 选祭品状态内点击其他怪兽仍按旧逻辑选择/取消。
    """
    return f"""
        pushfd
        pushad
        test byte ptr [{hex(ACTIVE_PLAYER)}], 1
        jz MD_NOT_MINE
        mov al, byte ptr [{hex(PHASE_WORD)}]
        shr al, 1
        and al, 7
        cmp al, 2
        je MD_PHASE_OK
        cmp al, 4
        jne MD_NOT_MINE
    MD_PHASE_OK:
        test byte ptr [{hex(CLICK_OWNER)}], 1
        jz MD_NOT_MINE
        cmp dword ptr [{hex(CLICK_BASE)}], 0
        jne MD_NOT_MINE
        mov ebp, dword ptr [{hex(CLICK_ZONE)}]
        and ebp, 7
        cmp ebp, 5
        jae MD_NOT_MINE
        imul ecx, ebp, {hex(FIELD_ZONE_STRIDE)}
        lea ecx, [ecx + {hex(FIELD_P1_BASE)}]
        movzx ebx, word ptr [ecx]
        and ebx, 0xfff
        jz MD_NOT_MINE
        cmp ebx, 0xfff
        je MD_NOT_MINE
        test byte ptr [ecx+6], 2
        jnz MD_FACEUP
        cmp byte ptr [{hex(OB_MODE_T)}], 0
        je MD_NOT_MINE
        jmp MD_OTHER_MONSTER
    MD_FACEUP:
        push ebx
        call {hex(SLOT2ID_VA)}
        add esp, 4
        cmp ax, {hex(RA_ID)}
        je MD_RA
        cmp ax, 0x776
        je MD_OBELISK

    MD_OTHER_MONSTER:
        call {hex(CLR_PEND_VA)}
        cmp byte ptr [{hex(OB_MODE_T)}], 0
        je MD_PASS
        mov eax, dword ptr [{hex(PHASE_WORD)}]
        cmp eax, dword ptr [{hex(OB_SELMARK_T)}]
        jne MD_OTHER_CLEAR
        xor eax, eax
        mov dword ptr [{hex(OB_IDLE_CNT)}], eax
        mov edx, ebp
        call {hex(OB_SEL_VA)}
        jmp MD_SKIP
    MD_OTHER_CLEAR:
        call {hex(CAVE_CLEAR_VA)}
        jmp MD_PASS

    MD_RA:
        cmp dword ptr [{hex(RA_MODE)}], 0
        jne MD_SKIP
        cmp dword ptr [{hex(RA_REVIVED)}], 0
        je MD_RA_NORMAL
        cmp dword ptr [{hex(OB_PEND_FRAME)}], 0
        jne MD_SKIP
        mov dword ptr [{hex(PROMPT_CARD)}], 2
        mov dword ptr [{hex(OB_PEND_ZONE)}], ebp
        mov dword ptr [{hex(OB_PEND_FRAME)}], 1
        jmp MD_SKIP
    MD_RA_NORMAL:
        mov eax, 1
        jmp MD_GOD_PENDING

    MD_OBELISK:
        cmp byte ptr [{hex(OB_MODE_T)}], 0
        jne MD_OB_MODE
        xor eax, eax
    MD_GOD_PENDING:
        mov dword ptr [{hex(PROMPT_CARD)}], eax
        mov eax, dword ptr [{hex(OB_PEND_FRAME)}]
        test eax, eax
        jz MD_OB_FIRST
        cmp ebp, dword ptr [{hex(OB_PEND_ZONE)}]
        jne MD_OB_FIRST
        call {hex(CLR_PEND_VA)}
        jmp MD_PASS
    MD_OB_FIRST:
        mov dword ptr [{hex(OB_PEND_ZONE)}], ebp
        push {OB_DOUBLE_FRAMES}
        pop eax
        mov dword ptr [{hex(OB_PEND_FRAME)}], eax
        jmp MD_SKIP
    MD_OB_MODE:
        mov eax, dword ptr [{hex(PHASE_WORD)}]
        cmp eax, dword ptr [{hex(OB_SELMARK_T)}]
        je MD_OB_KEEP
        call {hex(CAVE_CLEAR_VA)}
        jmp MD_PASS
    MD_OB_KEEP:
        xor eax, eax
        mov dword ptr [{hex(OB_IDLE_CNT)}], eax
        mov eax, ebp
        call {hex(OB_KEEP_VA)}
        jmp MD_SKIP

    MD_NOT_MINE:
        call {hex(CLR_PEND_VA)}
    MD_PASS:
        popad
        popfd
        or edx, 0x7f
        push edx
        call {hex(ENQ_VA)}
        add esp, 0x10
        jmp 0x5752FF
    MD_SKIP:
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

def obelisk_tick_code():
    """主循环每帧调用（仅翼神龙未选对象时）：
    - OB_PEND_FRAME > 0：巨神兵/翼神龙单击等待窗口倒计时；到 0 按 PROMPT_CARD 选提示文字并弹原生「是/否」选择框，置 -1。
    - OB_PEND_FRAME < 0：转到 OB_PROMPT_TICK_VA 等待原生对话框关闭并处理选择（不再用 Win32 MessageBox）。
    - 选祭品状态长时间无操作自动取消，避免残留状态误把之后召唤的怪兽献祭。"""
    return f"""
        pushfd
        pushad
        mov eax, dword ptr [{hex(OB_PEND_FRAME)}]
        test eax, eax
        js OT_PROMPT
        jz OT_CHECK_MODE
        dec eax
        mov dword ptr [{hex(OB_PEND_FRAME)}], eax
        jnz OT_DONE
        mov ebx, dword ptr [{hex(OB_PEND_ZONE)}]
        test byte ptr [{hex(ACTIVE_PLAYER)}], 1
        jz OT_PEND_CANCEL
        cmp ebx, 5
        jae OT_PEND_CANCEL
        mov eax, {hex(OB_PROMPT_TEXT_VA)}
        cmp dword ptr [{hex(PROMPT_CARD)}], 0
        je OT_SHOW_CHOICE
        cmp dword ptr [{hex(PROMPT_CARD)}], 1
        je OT_RA_TEXT
        mov eax, {hex(RA_REVIVE_TEXT_VA)}
        jmp OT_SHOW_CHOICE
    OT_RA_TEXT:
        mov eax, {hex(RA_PROMPT_TEXT_VA)}
    OT_SHOW_CHOICE:
        call {hex(OB_CHOICE_VA)}
        mov dword ptr [{hex(OB_PEND_FRAME)}], -1
        jmp OT_DONE
    OT_PEND_CANCEL:
        call {hex(CLR_PEND_VA)}
        jmp OT_DONE
    OT_CHECK_MODE:
        cmp byte ptr [{hex(OB_MODE_T)}], 0
        je OT_AUTO_RA
        inc dword ptr [{hex(OB_IDLE_CNT)}]
        cmp dword ptr [{hex(OB_IDLE_CNT)}], {OB_IDLE_LIMIT}
        jb OT_AUTO_RA
        call {hex(CAVE_CLEAR_VA)}
        mov dword ptr [{hex(OB_IDLE_CNT)}], 0
    OT_AUTO_RA:
        cmp dword ptr [{hex(RA_REVIVED)}], 0
        je OT_DONE
        cmp dword ptr [{hex(PROMPT_CARD)}], 0
        jne OT_DONE
        test byte ptr [{hex(ACTIVE_PLAYER)}], 1
        jz OT_DONE
        mov esi, {hex(FIELD_P1_BASE)}
        xor ebx, ebx
    OT_RA_SCAN:
        test byte ptr [esi+6], 2
        jz OT_RA_NEXT
        mov ax, word ptr [esi]
        and ax, 0xfff
        cmp ax, {hex(RA_SLOT)}
        je OT_RA_FOUND
    OT_RA_NEXT:
        add esi, {hex(FIELD_ZONE_STRIDE)}
        inc ebx
        cmp ebx, 5
        jb OT_RA_SCAN
        jmp OT_DONE
    OT_RA_FOUND:
        mov dword ptr [{hex(OB_PEND_ZONE)}], ebx
        mov byte ptr [{hex(PROMPT_CARD)}], 2
        mov byte ptr [{hex(OB_PEND_FRAME)}], {RA_AUTO_FRAMES}
        jmp OT_DONE
    OT_PROMPT:
        jmp {hex(OB_PROMPT_TICK_VA)}
    OT_DONE:
        popad
        popfd
        ret
    """

def obelisk_prompt_tick_code():
    """原生选择框显示中的每帧处理（OB_TICK 已 pushfd/pushad 后跳转进来）：
    - 原生对话框对象位于 [[0x5F3280]+0x1308]；[0xA53774] 为创建请求标志。
    - 两者都为 0 表示对话框已关闭，读取 [0xA558B4]：1=是→按 PROMPT_CARD 分发到巨神兵/翼神龙；其余→变更表示形式。"""
    return f"""
        mov eax, dword ptr [0x5F3280]
        test eax, eax
        jz OP_CLOSED
        cmp dword ptr [eax+0x1308], 0
        jne OP_DONE
        cmp byte ptr [0xA53774], 0
        jne OP_DONE
    OP_CLOSED:
        xor eax, eax
        mov dword ptr [{hex(OB_PEND_FRAME)}], eax
        mov dword ptr [{hex(OB_IDLE_CNT)}], eax
        mov ebx, dword ptr [{hex(OB_PEND_ZONE)}]
        dec eax
        mov dword ptr [{hex(OB_PEND_ZONE)}], eax
        cmp ebx, 5
        jae OP_CLEAR
        cmp byte ptr [0xA558B4], 1
        jne OP_CHANGE
        mov eax, ebx
        call {hex(PROMPT_YES_VA)}
        jmp OP_CLEAR
    OP_CHANGE:
        cmp dword ptr [{hex(PROMPT_CARD)}], 2
        je OP_RA_STAGE2
        call {hex(PROMPT_NO_VA)}
        jmp OP_CLEAR
    OP_RA_STAGE2:
        mov dword ptr [{hex(PROMPT_CARD)}], 1
        mov dword ptr [{hex(RA_REVIVED)}], 0
        mov dword ptr [{hex(OB_PEND_ZONE)}], ebx
        mov dword ptr [{hex(OB_PEND_FRAME)}], eax
        mov eax, {hex(RA_PROMPT_TEXT_VA)}
        call {hex(OB_CHOICE_VA)}
        jmp OP_DONE
    OP_CLEAR:
        xor eax, eax
        mov dword ptr [{hex(PROMPT_CARD)}], eax
    OP_DONE:
        popad
        popfd
        ret
    """

def clr_pend_code():
    """清掉巨神兵/翼神龙共用的单击待判定状态与提示框所属卡标记。"""
    return f"""
        xor eax, eax
        mov dword ptr [{hex(OB_PEND_FRAME)}], eax
        dec eax
        mov dword ptr [{hex(OB_PEND_ZONE)}], eax
        xor eax, eax
        mov dword ptr [{hex(PROMPT_CARD)}], eax
        ret
    """

def has_ra_target_code():
    """检查对方场上是否有表侧怪兽（神之火焰合法目标），返回 EAX=1/0。"""
    return f"""
        push 5
        pop ecx
        mov esi, {hex(FIELD_BASE)}
    HT_LOOP:
        movzx eax, word ptr [esi]
        and ax, 0xfff
        jz HT_NEXT
        cmp ax, 0xfff
        je HT_NEXT
        test byte ptr [esi+6], 2
        jnz HT_YES
    HT_NEXT:
        add esi, {hex(FIELD_ZONE_STRIDE)}
        dec ecx
        jnz HT_LOOP
        xor eax, eax
        ret
    HT_YES:
        xor eax, eax
        inc eax
        ret
    """

def prompt_yes_code():
    """原生选择框选「是」：
       PROMPT_CARD=0 巨神兵进入选祭品；
       =1 翼神龙检查 LP/对方表侧怪兽后进入神之火焰选对象；
       =2 特殊召唤翼神龙：支付 LP 至剩 100，支付数值加到攻/守。"""
    return f"""
        cmp dword ptr [{hex(PROMPT_CARD)}], 0
        je PY_OBELISK
        cmp dword ptr [{hex(PROMPT_CARD)}], 2
        je {hex(RA_BOOST_VA)}
        movzx eax, word ptr [{hex(LP_P1)}]
        cmp eax, 1000
        jbe PY_REJECT
        call {hex(HAS_RA_TARGET_VA)}
        test eax, eax
        jz PY_REJECT
        mov eax, ebx
        jmp {hex(START_RA_VA)}
    PY_OBELISK:
        mov eax, ebx
        jmp {hex(CAVE_START_VA)}
    PY_REJECT:
        push 2
        call {hex(SOUND_VA)}
        add esp, 4
        ret
    """

def prompt_no_code():
    """原生选择框选「否」：入队原生 0x807F 变更表示形式（合法性由游戏原逻辑处理）。"""
    return f"""
        push 0
        push 0
        push ebx
        push 0x807F
        call {hex(ENQ_VA)}
        add esp, 0x10
        ret
    """

def obelisk_help_pending0_code():
    """旧巨神兵 help04 入口：先把提示框归属卡置为巨神兵，再走共用单击等待窗口。"""
    return f"""
        mov dword ptr [{hex(PROMPT_CARD)}], 0
        jmp {hex(OB_HELP_PENDING_VA)}
    """

def ui_final_code():
    return """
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
        cmp ax, 0x456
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
    """

def ui_state14_code():
    return f"""
        mov ax, word ptr [0xA57802]
        cmp ax, 0x3B7
        je U14_go
        cmp ax, 0x454
        je U14_go
        cmp ax, 0x456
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
        mov ax, word ptr [0xA57802]
        cmp ax, 0x456
        jne U14_skip_cap
        call {hex(CAPTURE_VA)}
    U14_skip_cap:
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
    """

def ai_branch_code():
    return """
        cmp eax, 6
        ja AIB_high
        jmp 0x5B704F
    AIB_high:
        cmp di, 0x3B7
        je AIB_god
        cmp di, 0x454
        je AIB_god
        cmp di, 0x456
        je AIB_god
        mov dword ptr [0x5EAF00], -1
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
        mov dword ptr [0x5EAF00], -1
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
        mov dword ptr [0x5EAF04], eax
        mov dword ptr [0x5EAF08], 0
    AIB_loop:
        mov ecx, dword ptr [0x5EAF08]
        cmp ecx, 5
        jge 0x5B7279
        mov eax, dword ptr [0x5EAF04]
        and eax, 1
        imul eax, eax, 0xD44
        imul edx, ecx, 0x90
        add eax, edx
        movzx edx, word ptr [eax + 0xA55D74]
        and edx, 0xFFF
        je AIB_next
        mov eax, ecx
        shl eax, 8
        or eax, dword ptr [0x5EAF04]
        cmp eax, ebx
        je AIB_next
        cmp eax, dword ptr [esp+0x18]
        je AIB_next
        mov dword ptr [0x5EAF0C], eax
        push ecx
        push dword ptr [0x5EAF04]
        push esi
        call 0x56A0D0
        add esp, 0x0C
        test eax, eax
        je AIB_next
        mov eax, dword ptr [0x5EAF0C]
        jmp AIB_have3
    AIB_next:
        inc dword ptr [0x5EAF08]
        jmp AIB_loop
    AIB_have3:
        mov dword ptr [0x5EAF00], eax
        mov eax, dword ptr [esp+0x18]
        jmp 0x5B7159
    """

def place_ra_code():
    return f"""
        pushfd
        pushad
        mov eax, ebp
        and eax, 1
        mov edi, esi
        mov esi, eax
        call 0x5D9B40
        mov edi, dword ptr [esp+4]
        movzx eax, word ptr [edi]
        and eax, 0xfff
        jz PL_DONE
        cmp eax, 0xfff
        je PL_DONE
        push eax
        call {hex(SLOT2ID_VA)}
        add esp, 4
        and eax, 0xffff
        cmp eax, {hex(RA_ID)}
        jne PL_DONE
        mov eax, dword ptr [esp+8]
        and eax, 1
        cmp eax, 1
        jne PL_OPP
        cmp dword ptr [{hex(RA_NORMAL)}], 0
        je PL_DONE
        mov dword ptr [{hex(RA_NORMAL)}], 0
        jmp PL_DONE
    PL_OPP:
        cmp dword ptr [{hex(RA2_NORMAL)}], 0
        je PL_OPP_SPECIAL
        mov dword ptr [{hex(RA2_NORMAL)}], 0
        mov dword ptr [{hex(RA2_ACTIVE)}], 1
        jmp PL_DONE
    PL_OPP_SPECIAL:
        mov dword ptr [{hex(RA2_ACTIVE)}], 0
        jmp PL_DONE
    PL_DONE:
        popad
        popfd
        mov eax, dword ptr [edx]
        shr eax, 0xc
        jmp 0x56876A
    """

def poll_ra_code():
    """主循环每帧轮询：翼神龙已点选时，检测真实左键刚按下并点击对方表侧怪兽，支付1000LP并破坏。"""
    return f"""
        pushad
        call {hex(OB_AI_TICK_VA)}
        cmp byte ptr [{hex(RA_MODE)}], 0
        jne PR_ACTIVE
        call {hex(OB_TICK_VA)}
        call {hex(IS_LBUT_DOWN_VA)}
        test eax, eax
        jz PR_IDLE_UP
        cmp byte ptr [{hex(RA_MOUSE_PREV)}], 0
        jne PR_DONE
        mov byte ptr [{hex(RA_MOUSE_PREV)}], 1
        jmp PR_DONE
    PR_IDLE_UP:
        mov byte ptr [{hex(RA_MOUSE_PREV)}], 0
        jmp PR_DONE
    PR_ACTIVE:
        test byte ptr [{hex(ACTIVE_PLAYER)}], 1
        jz PR_CLEAR
        mov eax, dword ptr [{hex(PHASE_WORD)}]
        cmp eax, dword ptr [{hex(RA_MARK)}]
        jne PR_CLEAR
        call {hex(IS_LBUT_DOWN_VA)}
        test eax, eax
        jnz PR_DOWN
        mov byte ptr [{hex(RA_MOUSE_PREV)}], 0
        jmp PR_DONE
    PR_DOWN:
        cmp byte ptr [{hex(RA_MOUSE_PREV)}], 0
        jne PR_DONE
        mov byte ptr [{hex(RA_MOUSE_PREV)}], 1
        mov eax, dword ptr [{hex(CLICK_OWNER)}]
        and eax, 1
        test eax, eax
        jnz PR_DONE
        cmp dword ptr [{hex(CLICK_BASE)}], 0
        jne PR_DONE
        mov ebp, dword ptr [{hex(CLICK_ZONE)}]
        and ebp, 7
        cmp ebp, 5
        jae PR_DONE
        imul ecx, ebp, {hex(FIELD_ZONE_STRIDE)}
        lea ecx, [ecx + {hex(FIELD_BASE)}]
        movzx edx, word ptr [ecx]
        and edx, 0xfff
        jz PR_DONE
        cmp edx, 0xfff
        je PR_DONE
        test byte ptr [ecx + 6], 2
        jz PR_DONE
        mov eax, ebp
        call {hex(FIRE_RA_VA)}
        jmp PR_DONE
    PR_CLEAR:
        call {hex(CLEAR_RA_VA)}
    PR_DONE:
        popad
        push ecx
        mov eax, dword ptr [0x5f3498]
        jmp 0x4940d6
    """

def hud_sync_code():
    """把玩家实际 LP_P1 立刻同步到原生 LP 显示对象 [0x5F3280]+0xE68+player*0x40 的 +0x24。
    玩家索引为 1，对应对象在 [0x5F3280]+0xEA8；+0x20 存玩家索引，+0x24 是对应显示/滚动值。
    只改 LP_P1 不会自动刷新界面，必须同步这个真实显示对象，并清掉残留滚动状态。"""
    return f"""
        pushad
        mov eax, dword ptr [0x5F3280]
        test eax, eax
        jz HS_DONE
        lea esi, [eax + 0xEA8]
        cmp dword ptr [esi + 0x20], 1
        je HS_FOUND
        lea esi, [eax + 0xE68]
        cmp dword ptr [esi + 0x20], 1
        jne HS_DONE
    HS_FOUND:
        movzx edx, word ptr [{hex(LP_P1)}]
        mov dword ptr [esi + 0x24], edx
        xor eax, eax
        mov dword ptr [esi + 0x28], eax
        mov byte ptr [esi + 0x30], al
        mov dword ptr [esi + 0x34], 0x100
        mov dword ptr [esi + 0x3C], eax
    HS_DONE:
        popad
        ret
    """

def lp_anim_code():
    """LP 已由调用方直接改到新值后，刷新真实 HUD 显示对象并播放原生受伤音效（9）。
    注意：不能调用原版 0x47C4F0 滚动函数——它每帧会通过 0x573FB0 再扣一次实际 LP，
    调它会把已扣过的 LP 再扣一遍，导致 LP 变成 0 被判负。"""
    return f"""
        call {hex(HUD_SYNC_VA)}
        push 9
        call {hex(SOUND_VA)}
        add esp, 4
        ret
    """

def ra_boost_code():
    """特殊召唤的翼神龙：把 LP 支付到剩 100，支付数值加到翼神龙当前攻/守。
    特殊召唤时攻/守已置 0，因此第一次支付后就是 (原LP-100)/(原LP-100)；扣血同步真实 HUD+伤害音。"""
    return f"""
        pushfd
        pushad
        movzx eax, word ptr [{hex(LP_P1)}]
        cmp eax, 100
        jbe RB_REJECT
        sub eax, 100
        add dword ptr [{hex(RA_ATAK)}], eax
        add dword ptr [{hex(RA_ADEV)}], eax
        mov word ptr [{hex(LP_P1)}], 100
        call {hex(LP_ANIM_VA)}
        mov dword ptr [{hex(RA_REVIVED)}], 0
        jmp RB_DONE
    RB_REJECT:
        push 2
        call {hex(SOUND_VA)}
        add esp, 4
    RB_DONE:
        popad
        popfd
        ret
    """

def trap_lookup_code():
    """把动作 0x72 传入的 cardID 反查成卡槽号，再调用 0x402740(槽位) 返回卡牌类型。
    0x402740/0x4025f0 只接受卡槽号(0..0x45a)；直接传 cardID 会越界读 CARD_Prop 表导致崩溃。"""
    return """
        mov ebx, eax
        cld
        push 0
        call 0x4022e0
        pop ecx
        mov ecx, 0x5f2448
        call 0x542220
        mov edi, eax
        mov ecx, 0x45b
        mov eax, ebx
        repne scasw
        jne TL_NOT_FOUND
        mov eax, 0x45a
        sub eax, ecx
        push eax
        call 0x402740
        add esp, 4
        ret
    TL_NOT_FOUND:
        xor eax, eax
        ret
    """

def trap_god_code():
    """辅助函数：EAX=场地方(0/1), EDX=怪兽格(0..4)，返回 EAX=1 表示该格为表侧三幻神。
    放在 TRAP_LOOKUP 与 OB_ANYHELP 之间的 84 字节空隙。"""
    return f"""
        imul eax, eax, {hex(FIELD_OWNER_STRIDE)}
        imul esi, edx, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [eax + esi + {hex(FIELD_BASE)}]
        movzx esi, word ptr [edi]
        and esi, 0xfff
        jz CHK_NO
        cmp esi, 0xfff
        je CHK_NO
        test byte ptr [edi+6], 2
        jz CHK_NO
        push esi
        call {hex(SLOT2ID_VA)}
        add esp, 4
        movzx eax, ax
        sub eax, 0x776
        cmp eax, 2
        jbe CHK_YES
        cmp eax, 0x25d
        jne CHK_NO
    CHK_YES:
        mov eax, 1
        ret
    CHK_NO:
        xor eax, eax
        ret
    """

def trap_filter_code():
    """效果动作入队拦截：TRAP_GUARD=1 陷阱效果,=2 怪兽效果。
    0x79 破坏、0x7F 表示形式变更与 0x8F 移动/弹回均拦截对表侧三幻神所在格的动作。
    ECX=动作, EDX=v2, ESI=v3, EDI=v4；返回 EAX=1 表示丢弃该动作。"""
    return f"""
        pushad
        mov dword ptr [esp+0x1c], 0
        mov ecx, dword ptr [esp+0x18]
        mov eax, ecx
        and eax, 0x7fff
        cmp eax, 0x72
        je TF_EFF72
        cmp eax, 0x79
        je TF_DESTROY
        cmp eax, 0x7f
        je TF_DESTROY
        cmp eax, 0x8f
        je TF_MOVE
        cmp eax, 0x8
        je TF_OUT
        mov byte ptr [{hex(TRAP_GUARD)}], 0
        jmp TF_OUT
    TF_EFF72:
        movzx eax, word ptr [esp+0x14]
        call {hex(TRAP_LOOKUP_VA)}
        cmp eax, 8
        je TF_SET_TRAP
        cmp eax, 4
        jae TF_CLR
        mov byte ptr [{hex(TRAP_GUARD)}], 2
        jmp TF_OUT
    TF_SET_TRAP:
        mov byte ptr [{hex(TRAP_GUARD)}], 1
        jmp TF_OUT
    TF_CLR:
        mov byte ptr [{hex(TRAP_GUARD)}], 0
        jmp TF_OUT
    TF_DESTROY:
        cmp byte ptr [{hex(TRAP_GUARD)}], 0
        je TF_OUT
        mov eax, ecx
        shr eax, 15
        and eax, 1
        mov edx, dword ptr [esp+0x14]
        and edx, 7
        cmp edx, 5
        jae TF_OUT
        call {hex(TRAP_GOD_VA)}
        test eax, eax
        jz TF_OUT
        mov byte ptr [esp+0x1c], 1
        jmp TF_OUT
    TF_MOVE:
        cmp byte ptr [{hex(TRAP_GUARD)}], 0
        je TF_OUT
        mov edx, dword ptr [esp+0x14]
        cmp edx, 10
        jae TF_OUT
        and edx, 7
        cmp edx, 5
        jae TF_OUT
        mov eax, dword ptr [esp]
        and eax, 1
        call {hex(TRAP_GOD_VA)}
        test eax, eax
        jz TF_OUT
        mov byte ptr [esp+0x1c], 1
    TF_OUT:
        popad
        ret
    """

def obelisk_help_pending_code():
    """旧帮助钩子 help04 分支在 MODE=0 时的启动调用：
    不直接 START，而是设置与主点击入口相同的单击等待窗口；
    窗口内第二次 help04 点击取消待发动（并提示音）。寄存器由帮助钩子外层 popad/popfd 恢复。"""
    return f"""
        mov ebp, eax
        and ebp, 7
        mov eax, dword ptr [{hex(OB_PEND_FRAME)}]
        test eax, eax
        jz OH_SET
        cmp ebp, dword ptr [{hex(OB_PEND_ZONE)}]
        jne OH_SET
        xor eax, eax
        mov dword ptr [{hex(OB_PEND_FRAME)}], eax
        push 2
        call {hex(SOUND_VA)}
        add esp, 4
        ret
    OH_SET:
        mov dword ptr [{hex(OB_PEND_ZONE)}], ebp
        mov dword ptr [{hex(OB_PEND_FRAME)}], {OB_DOUBLE_FRAMES}
        ret
    """

def obelisk_choice_code():
    """弹出游戏原生「是/否」选择框（与左轮手枪龙/时间魔术师同款 UI）：
    - EAX = 提示文本地址；0x5bf800 设置提示文本并请求创建原生 UI；5bf9a0(1,0) 指定双按钮确认框。
    - 非阻塞返回；OB_TICK 置 OB_PEND_FRAME=-1，之后由 OB_PROMPT_TICK 等待原生对话框关闭并读取结果。"""
    return f"""
        pushfd
        pushad
        push eax
        call 0x5BF800
        add esp, 4
        push 0
        push 1
        call 0x5BF9A0
        add esp, 8
        popad
        popfd
        ret
    """

def sky_dragon_flash_code():
    """天空龙命中时闪原生怪兽效果发动动画。
    接到 0x5D9C08（原 mov edx,esi; shl edx,8 的 5 字节）：
    EDX = 对手场上天空龙所在格指针，ESI = 新上场怪兽所属玩家。
    仅我方(player1)天空龙调用 0xA5E200，之后补回原 mov/shl 指令。"""
    return f"""
        push eax
        mov eax, esi
        xor eax, 1
        jz SF_DONE
        mov eax, edx
        sub eax, {hex(FIELD_P1_BASE)}
        xor edx, edx
        mov ecx, {hex(FIELD_ZONE_STRIDE)}
        div ecx
        call {hex(SHOW_KOOKA_VA)}
    SF_DONE:
        pop eax
        mov edx, esi
        shl edx, 8
        ret
    """

def obelisk_fire_flash_code():
    """巨神兵选满2只祭品、效果开始结算时闪原生怪兽效果发动动画，并补回原音效调用。
    0x5EACBB 原 call SOUND_VA 改为 call 到这里；栈顶仍是原 push 1 参数。"""
    return f"""
        pushad
        mov eax, dword ptr [0x5EA85C]
        call {hex(SHOW_KOOKA_VA)}
        popad
        call {hex(SOUND_VA)}
        ret
    """

def overlay_launch_code():
    """游戏启动后在主循环里只执行一次：拼出同目录 slifer_summon_overlay.exe 并用 WinExec 拉起。"""
    return f"""
        pushad
        cmp byte ptr [{hex(OVERLAY_FLAG)}], 0
        jne OL_DONE
        mov byte ptr [{hex(OVERLAY_FLAG)}], 1
        push 260
        push {hex(OVERLAY_PATH_BUF)}
        push 0
        call dword ptr [0x5DA094]
        push {hex(OVERLAY_PATH_BUF)}
        call dword ptr [0x5DA068]
        test eax, eax
        jle OL_DONE
        mov ecx, eax
        lea edi, [{hex(OVERLAY_PATH_BUF)} + ecx - 1]
    OL_SCAN:
        cmp byte ptr [edi], 0x5c
        je OL_FOUND
        dec edi
        lea eax, [{hex(OVERLAY_PATH_BUF)}]
        cmp edi, eax
        jae OL_SCAN
        jmp OL_DONE
    OL_FOUND:
        inc edi
        push {hex(OVERLAY_STR_EXE)}
        push edi
        call dword ptr [0x5DA074]
        push {hex(OVERLAY_STR_KERNEL)}
        call dword ptr [0x5DA078]
        test eax, eax
        jz OL_DONE
        push {hex(OVERLAY_STR_WINEXEC)}
        push eax
        call dword ptr [0x5DA1C8]
        test eax, eax
        jz OL_DONE
        push 1
        push {hex(OVERLAY_PATH_BUF)}
        call eax
    OL_DONE:
        popad
        ret
    """

def obelisk_ai_tick_code():
    """CPU 巨神兵自动发动清场效果：
    条件：CPU 回合主要阶段1/2；CPU 场上表侧巨神兵(槽0x454)且另有至少2只怪兽；
          玩家场上有表侧怪兽；本回合/本阶段尚未自动发动过。
    动作：以 CPU 身份(动作不带玩家位0x8000)入队 0x57/0x95 解放两只怪兽，
          再按玩家巨神兵原有效果编码 0x79 破坏玩家场上表侧怪兽。"""
    return f"""
        call {hex(OVERLAY_LAUNCH_VA)}
        pushad
        test byte ptr [{hex(ACTIVE_PLAYER)}], 1
        jnz OAI_CLEAR
        cmp byte ptr [{hex(OB_AI_ARM)}], 0
        jne OAI_DONE
        movzx eax, byte ptr [{hex(PHASE_WORD)}]
        shr eax, 1
        and eax, 7
        cmp eax, 2
        je OAI_PHASE
        cmp eax, 4
        jne OAI_DONE
    OAI_PHASE:
        mov dword ptr [{hex(OB_AI_ZONE)}], -1
        xor ecx, ecx
    OAI_FIND:
        imul eax, ecx, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [eax + {hex(FIELD_BASE)}]
        movzx edx, word ptr [edi]
        and edx, 0xfff
        jz OAI_FIND_NEXT
        cmp edx, 0xfff
        je OAI_FIND_NEXT
        cmp edx, 0x454
        jne OAI_FIND_NEXT
        test byte ptr [edi + 6], 2
        jz OAI_FIND_NEXT
        mov dword ptr [{hex(OB_AI_ZONE)}], ecx
        jmp OAI_FIND_OK
    OAI_FIND_NEXT:
        inc ecx
        cmp ecx, 5
        jl OAI_FIND
        jmp OAI_CLEAR
    OAI_FIND_OK:
        mov dword ptr [{hex(OB_AI_C1)}], -1
        mov dword ptr [{hex(OB_AI_C2)}], -1
        xor ecx, ecx
    OAI_COLLECT:
        cmp ecx, dword ptr [{hex(OB_AI_ZONE)}]
        je OAI_COLLECT_NEXT
        imul eax, ecx, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [eax + {hex(FIELD_BASE)}]
        movzx edx, word ptr [edi]
        and edx, 0xfff
        jz OAI_COLLECT_NEXT
        cmp edx, 0xfff
        je OAI_COLLECT_NEXT
        cmp dword ptr [{hex(OB_AI_C1)}], -1
        jne OAI_TRY_C2
        mov dword ptr [{hex(OB_AI_C1)}], ecx
        jmp OAI_COLLECT_NEXT
    OAI_TRY_C2:
        mov dword ptr [{hex(OB_AI_C2)}], ecx
        jmp OAI_COLLECT_OK
    OAI_COLLECT_NEXT:
        inc ecx
        cmp ecx, 5
        jl OAI_COLLECT
        jmp OAI_CLEAR
    OAI_COLLECT_OK:
        xor ecx, ecx
    OAI_TGT_CHECK:
        imul eax, ecx, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [eax + {hex(FIELD_P1_BASE)}]
        movzx edx, word ptr [edi]
        and edx, 0xfff
        jz OAI_TGT_NEXT
        cmp edx, 0xfff
        je OAI_TGT_NEXT
        test byte ptr [edi + 6], 2
        jz OAI_TGT_NEXT
        jmp OAI_TGT_OK
    OAI_TGT_NEXT:
        inc ecx
        cmp ecx, 5
        jl OAI_TGT_CHECK
        jmp OAI_CLEAR
    OAI_TGT_OK:
        mov ebx, dword ptr [{hex(OB_AI_C1)}]
        push 0
        push 0
        push ebx
        push 0x57
        call {hex(ENQ_VA)}
        add esp, 16
        push 0
        push 0
        push ebx
        push 0x95
        call {hex(ENQ_VA)}
        add esp, 16
        mov ebx, dword ptr [{hex(OB_AI_C2)}]
        push 0
        push 0
        push ebx
        push 0x57
        call {hex(ENQ_VA)}
        add esp, 16
        push 0
        push 0
        push ebx
        push 0x95
        call {hex(ENQ_VA)}
        add esp, 16
        xor ebx, ebx
    OAI_KILL:
        imul eax, ebx, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [eax + {hex(FIELD_P1_BASE)}]
        movzx edx, word ptr [edi]
        and edx, 0xfff
        jz OAI_KILL_NEXT
        cmp edx, 0xfff
        je OAI_KILL_NEXT
        test byte ptr [edi + 6], 2
        jz OAI_KILL_NEXT
        movzx edx, word ptr [edi + 2]
        mov eax, edx
        shr eax, 14
        and eax, 1
        and edx, 1
        xor eax, edx
        cmp eax, 0
        setne al
        movzx eax, al
        add eax, 2
        push eax
        push 1
        push ebx
        push 0x79
        call {hex(ENQ_VA)}
        add esp, 16
    OAI_KILL_NEXT:
        inc ebx
        cmp ebx, 5
        jl OAI_KILL
        mov byte ptr [{hex(OB_AI_ARM)}], 1
        jmp OAI_DONE
    OAI_CLEAR:
        mov byte ptr [{hex(OB_AI_ARM)}], 0
    OAI_DONE:
        popad
        ret
    """

def build_all():
    blobs = {}
    blobs[TRAP_FILTER_VA] = asm(trap_filter_code(), TRAP_FILTER_VA)
    blobs[TRAP_LOOKUP_VA] = asm(trap_lookup_code(), TRAP_LOOKUP_VA)
    blobs[TRAP_GOD_VA] = asm(trap_god_code(), TRAP_GOD_VA)
    blobs[BLOCK2_VA] = asm(block2_code(), BLOCK2_VA)
    blobs[CAPTURE_VA] = asm(capture_code(), CAPTURE_VA)
    blobs[RA_CAP2_VA] = asm(ra_tribute_capture_code(), RA_CAP2_VA)
    assert len(blobs[RA_CAP2_VA]) <= AI_BRANCH_VA - RA_CAP2_VA, len(blobs[RA_CAP2_VA])
    blobs[R2_VA] = asm(r2_code(), R2_VA)
    assert len(blobs[R2_VA]) <= RA2_ATAK - R2_VA, len(blobs[R2_VA])
    blobs[SPECIAL_HELPER_VA] = asm(special_helper_code(), SPECIAL_HELPER_VA)
    blobs[END_HELPER_VA] = asm(end_helper_code(), END_HELPER_VA)
    blobs[CLEAR_RA_VA] = asm(clear_ra_code(), CLEAR_RA_VA)
    blobs[START_RA_VA] = asm(start_ra_code(), START_RA_VA)
    blobs[KEEP_RA_VA] = asm(keep_ra_code(), KEEP_RA_VA)
    blobs[FIRE_RA_VA] = asm(fire_ra_code(), FIRE_RA_VA)
    blobs[LP_ANIM_VA] = asm(lp_anim_code(), LP_ANIM_VA)
    assert len(blobs[LP_ANIM_VA]) <= RA_BOOST_VA - LP_ANIM_VA, len(blobs[LP_ANIM_VA])
    blobs[RA_BOOST_VA] = asm(ra_boost_code(), RA_BOOST_VA)
    assert len(blobs[RA_BOOST_VA]) <= RA_REVIVED - RA_BOOST_VA, len(blobs[RA_BOOST_VA])
    blobs[HELP_NEW_VA] = asm(help_new_code(), HELP_NEW_VA)
    blobs[OB_ANYHELP_VA] = asm(obelisk_anyhelp_code(), OB_ANYHELP_VA)
    assert len(blobs[OB_ANYHELP_VA]) <= EXT_SEC_VA + 0x400 - OB_ANYHELP_VA
    blobs[MAIN_DISP_VA] = asm(main_disp_code(), MAIN_DISP_VA)
    assert len(blobs[MAIN_DISP_VA]) <= EXT_SEC_VA + OBK_ALLOC_SIZE - MAIN_DISP_VA, len(blobs[MAIN_DISP_VA])
    blobs[OB_TICK_VA] = asm(obelisk_tick_code(), OB_TICK_VA)
    assert len(blobs[OB_TICK_VA]) <= PROMPT_YES_VA - OB_TICK_VA, len(blobs[OB_TICK_VA])
    blobs[PROMPT_YES_VA] = asm(prompt_yes_code(), PROMPT_YES_VA)
    assert len(blobs[PROMPT_YES_VA]) <= OB_PROMPT_TICK_VA - PROMPT_YES_VA, len(blobs[PROMPT_YES_VA])
    blobs[PROMPT_NO_VA] = asm(prompt_no_code(), PROMPT_NO_VA)
    assert len(blobs[PROMPT_NO_VA]) <= EXT_SEC_VA + 0xE80 - PROMPT_NO_VA, len(blobs[PROMPT_NO_VA])
    blobs[CLR_PEND_VA] = asm(clr_pend_code(), CLR_PEND_VA)
    assert len(blobs[CLR_PEND_VA]) <= OB_CHOICE_VA - CLR_PEND_VA, len(blobs[CLR_PEND_VA])
    blobs[HAS_RA_TARGET_VA] = asm(has_ra_target_code(), HAS_RA_TARGET_VA)
    assert len(blobs[HAS_RA_TARGET_VA]) <= 0x5D9F00 - HAS_RA_TARGET_VA, len(blobs[HAS_RA_TARGET_VA])
    blobs[OB_HELP_PENDING0_VA] = asm(obelisk_help_pending0_code(), OB_HELP_PENDING0_VA)
    assert len(blobs[OB_HELP_PENDING0_VA]) <= VARS_VA - OB_HELP_PENDING0_VA, len(blobs[OB_HELP_PENDING0_VA])
    blobs[OB_HELP_PENDING_VA] = asm(obelisk_help_pending_code(), OB_HELP_PENDING_VA)
    assert len(blobs[OB_HELP_PENDING_VA]) <= 0x5DA000 - OB_HELP_PENDING_VA, len(blobs[OB_HELP_PENDING_VA])
    blobs[PLACE_RA_VA] = asm(place_ra_code(), PLACE_RA_VA)
    assert len(blobs[PLACE_RA_VA]) <= PROMPT_NO_VA - PLACE_RA_VA, len(blobs[PLACE_RA_VA])
    blobs[ENQ_WRAP_VA] = asm(enq_wrapper_code(), ENQ_WRAP_VA)
    blobs[UI_FINAL_VA] = asm(ui_final_code(), UI_FINAL_VA)
    blobs[UI_STATE14_VA] = asm(ui_state14_code(), UI_STATE14_VA)
    blobs[AI_BRANCH_VA] = asm(ai_branch_code(), AI_BRANCH_VA)
    blobs[POLL_VA] = asm(poll_ra_code(), POLL_VA)
    blobs[OB_AI_TICK_VA] = asm(obelisk_ai_tick_code(), OB_AI_TICK_VA)
    assert OB_AI_TICK_VA + len(blobs[OB_AI_TICK_VA]) <= OVERLAY_LAUNCH_VA
    blobs[OVERLAY_LAUNCH_VA] = asm(overlay_launch_code(), OVERLAY_LAUNCH_VA)
    assert OVERLAY_LAUNCH_VA + len(blobs[OVERLAY_LAUNCH_VA]) <= OVERLAY_STR_EXE
    assert OVERLAY_PATH_BUF + 260 <= EXT_SEC_VA + OBK_ALLOC_SIZE
    blobs[SKY_FLASH_HELPER_VA] = asm(sky_dragon_flash_code(), SKY_FLASH_HELPER_VA)
    blobs[OB_FIRE_FX_VA] = asm(obelisk_fire_flash_code(), OB_FIRE_FX_VA)
    assert SKY_FLASH_HELPER_VA + len(blobs[SKY_FLASH_HELPER_VA]) <= 0x5EA400
    assert OB_FIRE_FX_VA + len(blobs[OB_FIRE_FX_VA]) <= 0x5D9E40
    blobs[OB_CHOICE_VA] = asm(obelisk_choice_code(), OB_CHOICE_VA)
    assert len(blobs[OB_CHOICE_VA]) <= 0x5D9FC0 - OB_CHOICE_VA, len(blobs[OB_CHOICE_VA])
    blobs[OB_PROMPT_TICK_VA] = asm(obelisk_prompt_tick_code(), OB_PROMPT_TICK_VA)
    assert len(blobs[OB_PROMPT_TICK_VA]) <= MAIN_DISP_VA - OB_PROMPT_TICK_VA, len(blobs[OB_PROMPT_TICK_VA])
    blobs[HUD_SYNC_VA] = asm(hud_sync_code(), HUD_SYNC_VA)
    assert len(blobs[TRAP_FILTER_VA]) <= EXT_SEC_VA + 0x200 - TRAP_FILTER_VA, len(blobs[TRAP_FILTER_VA])
    assert len(blobs[TRAP_LOOKUP_VA]) <= 0x380 - 0x345, len(blobs[TRAP_LOOKUP_VA])
    assert len(blobs[TRAP_GOD_VA]) <= 0x5EA3A0 - TRAP_GOD_VA, len(blobs[TRAP_GOD_VA])
    assert len(blobs[HUD_SYNC_VA]) <= EXT_SEC_VA + 0x300 - HUD_SYNC_VA, len(blobs[HUD_SYNC_VA])
    assert len(blobs[POLL_VA]) <= 0x5EB000 - POLL_VA, len(blobs[POLL_VA])
    assert OB_CHOICE_VA >= 0x5D9F40 and OB_CHOICE_VA + len(blobs[OB_CHOICE_VA]) <= 0x5D9FC0
    assert len(RA_PROMPT_TEXT.encode('gbk') + b'\x00') <= EXT_SEC_VA + EXT_SEC_SIZE - RA_PROMPT_TEXT_VA
    assert len(RA_REVIVE_PROMPT_TEXT.encode('gbk') + b'\x00') <= OB_TICK_VA - RA_REVIVE_TEXT_VA
    # .obk 内所有块不能互相重叠，也不能压到 VARS_VA 的变量区
    ext = sorted((va, va + len(b), len(b)) for va, b in blobs.items() if va >= EXT_SEC_VA)
    for i, (va, end, ln) in enumerate(ext):
        assert end <= EXT_SEC_VA + OBK_ALLOC_SIZE, hex(end)
        assert end <= VARS_VA or va >= VARS_VA + 0x30, ('VARS overlap', hex(va), hex(end))
        if i:
            assert ext[i - 1][1] <= va, ('blob overlap', hex(ext[i - 1][1]), hex(va))
    return blobs

def jmp_bytes(src_va, dst_va, n=5):
    return b'\xe9' + struct.pack('<i', dst_va - (src_va + 5)) + b'\x90' * (n - 5)

MASK_FILTER_VA = 0x5EAA00
MASK_FILTER_HOOK_VA = 0x576940
MASK_FILTER_HOOK_OFF = MASK_FILTER_HOOK_VA - 0x400000
MASK_FILTER_RETURN_VA = 0x576948

def mask_filter_code():
    """钩住通用效果目标结算 0x576940：若效果卡是陷阱或怪兽，则从目标掩码中剔除三幻神所在格。
    覆盖不取对象的全场破坏以及依赖目标掩码的怪兽效果；魔法卡保持可影响一回合。"""
    return asm(f"""
        pushfd
        pushad
        mov eax, dword ptr [esp + 0x28]
        test eax, eax
        jnz MF_HAS_REC
        jmp MF_PASS
    MF_HAS_REC:
        movzx eax, word ptr [eax]
        and eax, 0xfff
        push eax
        call 0x402740
        add esp, 4
        cmp ax, 8
        je MF_TYPE_OK
        cmp ax, 4
        jae MF_PASS
    MF_TYPE_OK:
        mov ebx, dword ptr [esp + 0x2c]
        xor esi, esi
    MF_LOOP:
        bt ebx, esi
        jnc MF_NEXT
        mov eax, esi
        and eax, 0xf
        cmp eax, 5
        jae MF_NEXT
        mov edx, esi
        shr edx, 4
        imul edx, edx, 0xD44
        imul eax, eax, 0x90
        add eax, edx
        lea edi, [eax + 0xA55D74]
        movzx eax, word ptr [edi]
        and eax, 0xfff
        je MF_NEXT
        cmp eax, 0xfff
        je MF_NEXT
        test byte ptr [edi + 6], 2
        je MF_NEXT
        push eax
        call 0x4022E0
        add esp, 4
        and eax, 0xffff
        cmp eax, 0x9D3
        je MF_CLEAR
        cmp eax, 0x776
        je MF_CLEAR
        cmp eax, 0x778
        jne MF_NEXT
    MF_CLEAR:
        movzx ebp, word ptr [edi]
        and ebp, 0xfff
        btr ebx, esi
        push 0
        push ebp
        push eax
        push esi
        push 5
        call 0x5EA500
        add esp, 20
    MF_NEXT:
        inc esi
        cmp esi, 32
        jl MF_LOOP
        mov dword ptr [esp + 0x2c], ebx
    MF_PASS:
        popal
        popfd
        mov eax, dword ptr [esp + 8]
        mov ecx, dword ptr [esp + 4]
        jmp {hex(MASK_FILTER_RETURN_VA)}
    """, MASK_FILTER_VA)

def special_helper_code():
    """标记本次特殊召唤(0xE6,a4=4)的三幻神，按当前回合方记录到对应阵营掩码：
       P1(玩家) bit0-2：0x9D3=1,0x776=2,0x778=4；P2(对手) 同三位左移8。"""
    return f"""
        pushad
        mov esi, ecx
        and esi, 1
        mov edx, 2
        cmp eax, 0x776
        je SP_MARK
        mov edx, 1
        cmp eax, 0x9d3
        je SP_MARK
        cmp eax, 0x778
        jne SP_DONE
        test esi, esi
        jz SP_RA_OPP
        or dword ptr [{hex(REVIVED_MASK)}], 4
        call {hex(CLEAR_RA_VA)}
        mov dword ptr [{hex(RA_ATAK)}], 0
        mov dword ptr [{hex(RA_ADEV)}], 0
        mov dword ptr [{hex(RA_ACTIVE)}], 1
        mov dword ptr [{hex(RA_OWNER)}], 1
        mov dword ptr [{hex(RA_NORMAL)}], 0
        mov dword ptr [{hex(RA_REVIVED)}], 1
        jmp SP_DONE
    SP_RA_OPP:
        or dword ptr [{hex(REVIVED_MASK)}], 0x400
        jmp SP_DONE
    SP_MARK:
        test esi, esi
        jnz SP_MARK_P1
        shl edx, 8
    SP_MARK_P1:
        or dword ptr [{hex(REVIVED_MASK)}], edx
    SP_DONE:
        popad
        ret
    """

def end_helper_code():
    """回合结束送墓：同时扫描 P1 与 P2 场地。
       P1 己方神卡用 0x8057+0x8095 解放送墓；P2 对方神卡用 0x79 破坏送墓。"""
    return f"""
        pushad
        mov ebp, dword ptr [{hex(REVIVED_MASK)}]
        test ebp, ebp
        jz EN_DONE
        cmp byte ptr [esp + 0x1c], 0
        jne EN_SEND
        movzx eax, byte ptr [{hex(PHASE_WORD)}]
        shr eax, 1
        and eax, 7
        cmp eax, 5
        jne EN_DONE
    EN_SEND:
        mov dword ptr [{hex(REVIVED_MASK)}], 0
        xor esi, esi
    EN_SIDE:
        test esi, esi
        jnz EN_SIDE_P2
        mov edx, {hex(FIELD_P1_BASE)}
        mov ecx, ebp
        and ecx, 7
        jmp EN_ROW
    EN_SIDE_P2:
        mov edx, {hex(FIELD_BASE)}
        mov ecx, ebp
        shr ecx, 8
        and ecx, 7
    EN_ROW:
        test ecx, ecx
        jz EN_SIDE_NEXT
        push ecx
        push edx
        xor ebx, ebx
    EN_LOOP:
        mov edx, dword ptr [esp]
        imul eax, ebx, {hex(FIELD_ZONE_STRIDE)}
        lea edi, [edx + eax]
        movzx eax, word ptr [edi]
        and eax, 0xfff
        jz EN_NEXT
        cmp eax, 0xfff
        je EN_NEXT
        test byte ptr [edi + 6], 2
        jz EN_NEXT
        push eax
        call {hex(SLOT2ID_VA)}
        add esp, 4
        and eax, 0xffff
        mov edx, 0
        cmp eax, 0x9d3
        jne EN_C1
        mov edx, 1
        jmp EN_BIT
    EN_C1:
        cmp eax, 0x776
        jne EN_C2
        mov edx, 2
        jmp EN_BIT
    EN_C2:
        cmp eax, 0x778
        jne EN_NEXT
        mov edx, 4
    EN_BIT:
        test dword ptr [esp + 4], edx
        jz EN_NEXT
        test esi, esi
        jnz EN_KILL_P2
        push 0
        push 0
        push ebx
        push 0x8057
        call {hex(ENQ_VA)}
        add esp, 16
        push 0
        push 0
        push ebx
        push 0x8095
        call {hex(ENQ_VA)}
        add esp, 16
        jmp EN_NEXT
    EN_KILL_P2:
        movzx edx, word ptr [edi + 2]
        mov ecx, edx
        shr ecx, 14
        and ecx, 1
        and edx, 1
        xor ecx, edx
        cmp ecx, 0
        setne cl
        movzx ecx, cl
        add ecx, 2
        push ecx
        push 1
        push ebx
        push 0x79
        call {hex(ENQ_VA)}
        add esp, 16
    EN_NEXT:
        inc ebx
        cmp ebx, 5
        jl EN_LOOP
        pop edx
        pop ecx
    EN_SIDE_NEXT:
        inc esi
        cmp esi, 2
        jl EN_SIDE
    EN_DONE:
        popad
        ret
    """

def enq_wrapper_code():
    return f"""
        pushad
        mov ecx, dword ptr [esp + 0x24]
        mov edx, dword ptr [esp + 0x28]
        mov esi, dword ptr [esp + 0x2c]
        mov edi, dword ptr [esp + 0x30]
        push edi
        push esi
        push edx
        push ecx
        push 1
        call {hex(LOG_VA)}
        add esp, 20
        mov ecx, dword ptr [esp + 0x24]
        mov edx, dword ptr [esp + 0x28]
        mov edi, dword ptr [esp + 0x30]
        call {hex(TRAP_FILTER_VA)}
        test eax, eax
        jnz EW_DROP
        mov ecx, dword ptr [esp + 0x24]
        mov edx, dword ptr [esp + 0x28]
        mov esi, dword ptr [esp + 0x2c]
        mov edi, dword ptr [esp + 0x30]
        call {hex(RA_CAP2_VA)}
        mov ecx, dword ptr [esp + 0x24]
        mov edx, dword ptr [esp + 0x28]
        mov esi, dword ptr [esp + 0x2c]
        mov edi, dword ptr [esp + 0x30]
        mov eax, ecx
        and eax, 0x7fff
        cmp eax, 0xe6
        jne EW_CHECKEND
        cmp edi, 4
        jne EW_CHECKEND
        mov eax, edx
        and eax, 0xfff
        mov ecx, dword ptr [esp + 0x24]
        shr ecx, 15
        and ecx, 1
        call {hex(SPECIAL_HELPER_VA)}
        mov ecx, dword ptr [esp + 0x24]
    EW_CHECKEND:
        cmp dword ptr [{hex(REVIVED_MASK)}], 0
        je EW_FWD
        xor eax, eax
        call {hex(END_HELPER_VA)}
    EW_FWD:
        popad
        mov eax, dword ptr [0xA54E5C]
        jmp 0x5B9175
    EW_DROP:
        popad
        ret
    """

# 巨神兵/翼神龙共用的原生怪兽效果发动动画函数（0xA5E200，按场地区域取卡，兼容翼神龙）
SHOW_KOOKA_GOOD = bytes.fromhex(
    '53565783ec3089c383e30769d3900000000fb782b86aa50025ff0f000085c00f8492000000'
    '894424146a00536a01e8adec9bff83c40c85c0747d8d5424105289c1e80aa99bff682c010000'
    'e880bfaeff83c40485c0746089c68d542410528b4424185089f1e8f61f9fff89c685f67447'
    '8d0c246a006a00e834e19aff8b04248d0c24ff50048d0c2489742404894c240c894c24088b'
    '1580325f008dba281300008b4f088d0424505189f9e831e19aff8d0c24e889df9aff83c430'
    '5f5e5bc3')

# 旧代码洞里仍被其他补丁钩子使用的代码块，补丁时必须原样恢复，不能拿来做新代码洞：
#  0x5EA5C0..640：旧ENQ日志包装(已不用) + 0x5EA600 AI动作日志桩(5AF439 跳入)
#  0x5EA760..800：0x5EA780 怪兽召唤检查跳板(4062B2 跳入) + 0x5EA7CC 旧选择高亮代码
LEGACY_CAVE_RESTORE = [
    (0x5EA5C0,
     bytes.fromhex('608b4c24248b5424288b74242c8b7c2430575652516a01e824ffffff83c41461a15c4ea500e98bebfcff').ljust(0x40, b'\x00') +
     bytes.fromhex('608b44241c8b4c24248b5424288b5c2430535251506a04e8e4feffff83c414615f5e5d5bc3').ljust(0x40, b'\x00')),
    (0x5EA760, bytes.fromhex(
        '0000000000000000000000000000000000000000000000000000000000000000'
        '85c0740c89c1e8c5e3e2ffe929bbe1ff60'
        '0fb705a050a5000fb70da250a5000fb715a650a5008b35a450a500525651506a06e849fdffff83c41461'
        '83c4048025ad58a500bfe90cbce1ff0000'
        '9c6089c383e30789d8c1e00883c801b903000000e87b030000619dc3'
        '0000'
        'e871030000619dc3'
        '01b903000000e863030000619dc3')),
]

# 天空龙补丁会清空 0x5EA300..0x5EB000；以下旧版巨神兵选择/清理函数不包含在新 blobs 中，
# 但主流程仍会调用，必须在天空龙补丁之后恢复，否则点巨神兵会跳进空代码。
LEGACY_OBELISK_RESTORE = [
    (0x5EA69F, bytes.fromhex(
        '9c60833d50a85e0000740aa15ca85e00e88c040000a154a85e0083f8ff7405e87d040000'
        'a158a85e0083f8ff7405e86e040000c70550a85e0000000000c70554a85e00ffffffff'
        'c70558a85e00ffffffffc70560a85e0000000000619dc3')),
    (0x5EAB60, bytes.fromhex('6a006a0051506a0de893f9ffff83c414c3')),
    (0x5EABF0, bytes.fromhex(
        '9c6089c383e307c70550a85e0001000000c70554a85e00ffffffffc70558a85e00ffffffff'
        '891d5ca85e00a1fa77a500a360a85e0089d8e8f4feffff89d8e8cd3547006a01e80643e6ff'
        '83c40489d8c1e00883c801b901000000e811ffffff619dc3')),
    (0x5EAC60, bytes.fromhex(
        '89d383e3073b1d54a85e00743b3b1d58a85e007433833d54a85e00ff7535891d54a85e00'
        '89d8e895feffff6a01e8ae42e6ff83c40489d8c1e00883c801b901000000e8b9feffffc3'
        '6a02e89142e6ff83c404c3891d58a85e006a01e88042e6ff83c4046a006a008b1558a85e00'
        'c1e208a154a85e0009c252a15ca85e00c1e00883c801506a0ae815f8ffff83c414bf54a85e00'
        'bb020000008b17b8578000006a006a005250e866e4fcff83c4108b17b8958000006a006a005250'
        'e851e4fcff83c41083c7044b75d0e872f9ffffbf745da50031db69c3900000008d2c070fb74500'
        '25ff0f000074363dff0f0000742f0fb7550289d1c1e90e83e10183e20131d183f9000f95c10fb6c9'
        '83c102b879000000516a015350e8f5e3fcff83c4104383fb057cb06a01e8b541e6ff83c404c300')),
]

# 旧独立补丁脚本留下、当前主脚本尚未重新生成但钩子仍会跳入的代码桩。
# 重建时必须原样恢复，否则钩子会跳进全零或被新代码覆盖的内存导致卡死。
# .obk 0xA5E2FF..0xA5E345 是底包原有 IS_LBUT_DOWN(0xA5E300) 函数及对齐字节，必须保留
OBK_BASE_TAIL_RESTORE = bytes.fromhex(
    '00'
    '5356a1c0e3a50085c075246880e3a500ff15d0a15d0085c0742668a0e3a50050ff15c8a15d0085c07416'
    'a3c0e3a5006a01ffd066a900800f95c00fb6c05e5bc331c05e5bc3')

LEGACY_COMPAT_STUBS = [
    (0x5D9A97, 'f647060266894f06740af6c1027414e99ae2e2fff6c102740ae88b000000e98be2e2ffe974e2e2ff'),  # flip_fix
    (0x5D9C21, '9c6089f10fb6461183e00fc1e0080fb6561083e20109c2e8c306010084c0750c619d8a561031c0e91333fbff619de94533fbff'),  # attack_negate
    (0x5D9E40, '9c6089d989f083e00189fa83e20fc1e20809c2e8a804010084c0750c619da0ec77a500e95538fbff619de9e339fbff'),  # holy_lance
    (0x5D9E70, '9c6089d989f083e00189fa83e20fc1e20809c2e87804010084c0750c619da0ec77a500e9ed38fbff619de9b339fbff'),  # magic_cylinder
    (0x5D9EA0, '9c6089d989f083e00189fa83e20fc1e20809c2e84804010084c0750d619d83e6018d0476e94539fbff619de98239fbff'),  # weaken_mask
    (0x5EA640, '9c608b4c24508b54241481e2ff0000000fb6c3c1e00809c2e8a3fcffff84c07537619d85c07c2c8d04408b04c5b0d05e0085c0741e31c988dd88d18b54242c5152ffd083c40885c00f843898fcffe97d97fcffe97c97fcff619de92798fcff'),  # immunity AI filter
    (0x5EA728, '9c6089d989fa83e20189f083e00fc1e00809c2e8c0fbffff84c07512619d565753e832d1f8ff83c40ce91d2dfaff619de9162dfaff'),  # traphole
]

LEGACY_COMPAT_HOOKS = [
    (0x407D2D, 6, '66894f067512', 0x5D9A97),
    (0x58CF5B, 5, '8a561033c0', 0x5D9C21),
    (0x58D6B8, 5, 'a0ec77a500', 0x5D9E40),
    (0x58D780, 5, 'a0ec77a500', 0x5D9E70),
    (0x58D808, 5, '83e6018d04', 0x5D9EA0),
    (0x5B3DE5, 5, '85c07c2b8d', 0x5EA640),
    (0x58D468, 5, '565753e810', 0x5EA728),
]

def ensure_obk_capacity(data):
    """把 .obk 从 0x1000 扩到 0x2000（8KB），返回 .obk 文件偏移 raw。
    原版底包没有 .obk；旧补丁创建的是 0x1000 单页。扩页只在文件末尾追加，
    并更新节表 VirtualSize/SizeOfRawData 与 PE SizeOfImage，避免覆盖任何字节。"""
    e_lfanew = struct.unpack_from('<I', data, 0x3C)[0]
    num = struct.unpack_from('<H', data, e_lfanew + 6)[0]
    opt_size = struct.unpack_from('<H', data, e_lfanew + 20)[0]
    sec_tab = e_lfanew + 24 + opt_size
    for i in range(num):
        off = sec_tab + i * 40
        if bytes(data[off:off + 8]).rstrip(b'\x00') != b'.obk':
            continue
        raw = struct.unpack_from('<I', data, off + 20)[0]
        rawsize = struct.unpack_from('<I', data, off + 16)[0]
        if rawsize < OBK_ALLOC_SIZE:
            assert raw + rawsize == len(data), (hex(raw), hex(rawsize), hex(len(data)))
            data.extend(b'\x00' * (OBK_ALLOC_SIZE - rawsize))
            struct.pack_into('<I', data, off + 8, OBK_ALLOC_SIZE)   # VirtualSize
            struct.pack_into('<I', data, off + 16, OBK_ALLOC_SIZE)  # SizeOfRawData
            img_off = e_lfanew + 24 + 56  # OptionalHeader.SizeOfImage
            va_rva = struct.unpack_from('<I', data, off + 12)[0]
            old_img = struct.unpack_from('<I', data, img_off)[0]
            new_img = max(old_img, va_rva + OBK_ALLOC_SIZE)
            struct.pack_into('<I', data, img_off, new_img)
        return raw
    raise AssertionError('no .obk section')

def apply_patch(data):
    blobs = build_all()
    raw = ensure_obk_capacity(data)
    # 写入 .obk 代码（从 0x400 开始整块覆盖，保留旧 0x000..0x3C3 巨神兵代码）
    data[raw + 0x3D0:raw + EXT_SEC_SIZE] = b'\x00' * (EXT_SEC_SIZE - 0x3D0)
    data[raw + EXT_SEC_SIZE:raw + OBK_ALLOC_SIZE] = b'\x00' * (OBK_ALLOC_SIZE - EXT_SEC_SIZE)
    # 清掉以前误放在 0x3B0 的 HUD 代码，恢复 GetAsyncKeyState 字符串结尾与 LBUT_CACHE 原状
    data[raw + 0x3B0:raw + 0x3D0] = b'\x00' * 0x20
    data[raw + 0x345:raw + 0x380] = b'\x00' * (0x380 - 0x345)
    # 恢复 .obk 0x2FF..0x345 的底包 IS_LBUT_DOWN 函数（之前误把帮助桩放到这里导致启动崩溃）
    assert len(OBK_BASE_TAIL_RESTORE) == 0x345 - 0x2FF
    data[raw + 0x2FF:raw + 0x345] = OBK_BASE_TAIL_RESTORE
    # 恢复 IS_LBUT_DOWN(0xA5E300) 依赖的 LoadLibraryA/GetProcAddress 字符串与函数指针缓存
    data[raw + 0x380:raw + 0x3D0] = bytes.fromhex(
        '7573657233322e646c6c000000000000000000000000000000000000000000004765744173796e634b657953746174650000000000000000000000000000000000000000000000000000000000000000')
    # 修复前缀事故残留的动画函数截断：恢复完整 SHOW_KOOKA
    data[raw + 0x200:raw + 0x200 + len(SHOW_KOOKA_GOOD)] = SHOW_KOOKA_GOOD
    # 彻底清空 0x5D9ED0..0x5D9F40：0x5D9F00 起是旧钩子的战斗记录数组，之前误放的点击入口必须清掉
    data[RA_CLICK_A_VA - 0x400000:0x5D9F40 - 0x400000] = b'\x00' * (0x5D9F40 - RA_CLICK_A_VA)
    for va, code in blobs.items():
        o = raw + (va - EXT_SEC_VA) if va >= EXT_SEC_VA else va - 0x400000
        assert 0 <= o and o + len(code) <= len(data), (hex(va), hex(o))
        data[o:o + len(code)] = code
    # 旧巨神兵帮助钩子（.obk 0x000）：helpID!=4 时改跳 OB_ANYHELP_VA，由小桩决定是否伪装为 help04
    assert data[raw + 0x06:raw + 0x09] == bytes.fromhex('83f804')
    assert data[raw + 0x09:raw + 0x0B] == b'\x0f\x85'
    data[raw + 0x09:raw + 0x0F] = b'\x0f\x85' + struct.pack('<i', OB_ANYHELP_VA - (EXT_SEC_VA + 0x0F))
    # 变量初始化（含 PROMPT_CARD）
    vo = raw + (VARS_VA - EXT_SEC_VA)
    struct.pack_into('<12I', data, vo, 0, 0xFFFFFFFF, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    # 对手翼神龙数值与双方通常召唤祭品捕获状态（RA_PEND_OWNER 初始 -1）
    struct.pack_into('<8I', data, raw + (RA2_ATAK - EXT_SEC_VA),
                     0, 0, 0, 0, 0xFFFFFFFF, 0, 0, 0)
    struct.pack_into('<III', data, raw + (OB_PEND_FRAME - EXT_SEC_VA), 0, 0xFFFFFFFF, 0)
    struct.pack_into('<IIII', data, raw + (OB_AI_VARS_VA - EXT_SEC_VA), 0, 0xFFFFFFFF, 0xFFFFFFFF, 0xFFFFFFFF)
    data[raw + (OVERLAY_FLAG - EXT_SEC_VA)] = 0
    for off, bb in [(OVERLAY_STR_EXE - EXT_SEC_VA, b"slifer_summon_overlay.exe\x00"),
                    (OVERLAY_STR_KERNEL - EXT_SEC_VA, b"kernel32.dll\x00"),
                    (OVERLAY_STR_WINEXEC - EXT_SEC_VA, b"WinExec\x00")]:
        data[raw + off:raw + off + len(bb)] = bb
    # 恢复旧代码洞里仍被其他钩子使用的代码（AI日志桩 0x5EA600、召唤检查跳板 0x5EA780）
    for va, legacy in LEGACY_CAVE_RESTORE:
        off = va - 0x400000
        data[off:off + len(legacy)] = legacy
    # 恢复旧版巨神兵开始/选祭品/清理函数与变量（天空龙补丁会清空该区域）
    for va, legacy in LEGACY_OBELISK_RESTORE:
        off = va - 0x400000
        data[off:off + len(legacy)] = legacy
    struct.pack_into('<IIIII', data, 0x1EA850, 0, 0xFFFFFFFF, 0xFFFFFFFF, 0, 0)
    # 恢复旧独立补丁仍被钩子跳入的代码桩（反转召唤/攻击无效/攻击反应陷阱/AI筛选/落穴）
    for va, hexcode in LEGACY_COMPAT_STUBS:
        code = bytes.fromhex(hexcode)
        off = va - 0x400000
        assert 0 <= off and off + len(code) <= len(data), hex(va)
        data[off:off + len(code)] = code
    # 恢复旧钩子，保证旧代码桩确实会被调用，而非继续指向空内存或被覆盖区
    for va, n, orig_hex, target_va in LEGACY_COMPAT_HOOKS:
        off = va - 0x400000
        cur = bytes(data[off:off + n])
        orig = bytes.fromhex(orig_hex)
        hooked = jmp_bytes(va, target_va, n)
        assert cur in (orig, hooked) or cur[0] == 0xE9, (hex(va), cur.hex())
        data[off:off + n] = hooked
    # 巨神兵原生选择框文本（放到攻击无效旧桩后的 92B 空洞，避开 AI 免疫目标筛选旧桩）
    data[0x5D9C54 - 0x400000:0x5D9CB0 - 0x400000] = b'\x00' * (0x5D9CB0 - 0x5D9C54)
    prompt_text = OB_PROMPT_TEXT.encode('gbk') + b'\x00'
    assert len(prompt_text) <= 0x5D9CB0 - OB_PROMPT_TEXT_VA, len(prompt_text)
    data[OB_PROMPT_TEXT_VA - 0x400000:OB_PROMPT_TEXT_VA - 0x400000 + len(prompt_text)] = prompt_text
    # 翼神龙原生选择框文本（.obk 0xA5EFB4..0xA5F000，避开 ENQ_WRAP 与 PLACE_RA）
    ra_prompt_text = RA_PROMPT_TEXT.encode('gbk') + b'\x00'
    ra_text_off = raw + (RA_PROMPT_TEXT_VA - EXT_SEC_VA)
    assert len(ra_prompt_text) <= EXT_SEC_VA + EXT_SEC_SIZE - RA_PROMPT_TEXT_VA, len(ra_prompt_text)
    data[ra_text_off:ra_text_off + len(ra_prompt_text)] = ra_prompt_text
    # 复活翼神龙第一问原生选择框文本（.obk 第二页）
    rev_text = RA_REVIVE_PROMPT_TEXT.encode('gbk') + b'\x00'
    rev_off = raw + (RA_REVIVE_TEXT_VA - EXT_SEC_VA)
    assert len(rev_text) <= OB_TICK_VA - RA_REVIVE_TEXT_VA, len(rev_text)
    data[rev_off:rev_off + len(rev_text)] = rev_text
    struct.pack_into('<I', data, raw + (RA_REVIVED - EXT_SEC_VA), 0)
    # 9星 CPU 卡组池：原6套 8901/8902/9001/8903/9002/8904 -> 增加第7套 9003（tiankonglong 卡组）
    assert CPU_9003_STR_VA + len(CPU_9003_STR) <= RA_REVIVE_TEXT_VA
    data[raw + (CPU_9003_STR_VA - EXT_SEC_VA):raw + (CPU_9003_STR_VA - EXT_SEC_VA) + len(CPU_9003_STR)] = CPU_9003_STR
    struct.pack_into('<I', data, 0x5DB0A4 - 0x400000, 7)       # 9星卡组数量 6 -> 7
    struct.pack_into('<I', data, 0x5DB168 - 0x400000, CPU_9003_STR_VA)  # 第7个槽位指向 "9003"
    # ENQ 动作日志包装 + 三幻神特殊召唤（死者苏生等）落地与结束阶段送墓
    data[ENQ_VA - 0x400000:ENQ_VA - 0x400000 + 5] = jmp_bytes(ENQ_VA, ENQ_WRAP_VA)
    # BLOCK 跳板
    data[BLOCK_OLD_VA - 0x400000:BLOCK_OLD_VA - 0x400000 + 5] = jmp_bytes(BLOCK_OLD_VA, BLOCK2_VA)
    # 帮助/主钩/伤害计算钩
    data[HELP_HOOK_OFF:HELP_HOOK_OFF + 5] = jmp_bytes(HELP_HOOK_VA, HELP_NEW_VA)
    data[MAIN_HOOK_OFF:MAIN_HOOK_OFF + 5] = jmp_bytes(MAIN_HOOK_VA, MAIN_DISP_VA)
    data[R_HOOK_OFF:R_HOOK_OFF + 5] = jmp_bytes(R_HOOK_VA, R2_VA)
    data[PLACE_OFF:PLACE_OFF + 5] = jmp_bytes(PLACE_VA_HOOK, PLACE_RA_VA)
    # 0x5EAA00 已是天空龙补丁 AI_BRANCH 的新家，绝不能再清空；
    # 巨神兵帮助待判定桩已搬去 .obk 0xA5E2FF，不再覆盖 AI_BRANCH。
    # 旧巨神兵帮助钩子 help04 -> MODE=0 的启动先置 PROMPT_CARD=0，再走单击等待窗口
    hsrc = 0xA5E0F1
    cur = data[raw + 0xF1:raw + 0xF6]
    assert cur[0] == 0xE8, cur.hex()
    cold = hsrc + 5 + struct.unpack_from('<i', cur, 1)[0]
    assert cold in (CAVE_START_VA, OB_HELP_PENDING_VA, OB_HELP_PENDING0_VA, 0x5EAAE0, EXT_SEC_VA + 0x2FF), hex(cold)
    data[raw + 0xF1:raw + 0xF6] = b'\xe8' + struct.pack('<i', OB_HELP_PENDING0_VA - (hsrc + 5))
    # 魔法/陷阱不取对象全场破坏（雷击等）通用过滤：从目标掩码剔除三幻神
    mf = mask_filter_code()
    assert len(mf) <= 0x120, len(mf)
    data[MASK_FILTER_VA - 0x400000:MASK_FILTER_VA - 0x400000 + len(mf)] = mf
    # 0x5EAA00..0x5EAAE0 已由通用目标过滤代码占用；清掉天空龙旧 AI_BRANCH 在 0x5EAAE0..0x5EAB1E 的尾部残留
    assert MASK_FILTER_VA + len(mf) <= 0x5EAAE0, hex(MASK_FILTER_VA + len(mf))
    data[0x1EAAE0:0x1EAB1E] = b'\x00' * (0x5EAB1E - 0x5EAAE0)
    data[MASK_FILTER_HOOK_OFF:MASK_FILTER_HOOK_OFF + 8] = jmp_bytes(MASK_FILTER_HOOK_VA, MASK_FILTER_VA, 8)
    data[HL_ADD_VA - 0x400000:HL_ADD_VA - 0x400000 + len(HL_ADD_CODE)] = HL_ADD_CODE
    data[HL_DEL_VA - 0x400000:HL_DEL_VA - 0x400000 + len(HL_DEL_CODE)] = HL_DEL_CODE
    data[AI_BRANCH_HOOK_OFF:AI_BRANCH_HOOK_OFF + 5] = jmp_bytes(AI_BRANCH_HOOK_VA, AI_BRANCH_VA)
    # 主循环每帧轮询翼神龙目标点击，不再依赖帮助提示回调
    data[POLL_HOOK_OFF:POLL_HOOK_OFF + 6] = jmp_bytes(POLL_HOOK_VA, POLL_VA, 6)
    # 三幻神效果闪光：天空龙命中闪原生动画 / 巨神兵结算闪原生动画
    sky_call = b'\xe8' + struct.pack('<i', SKY_FLASH_HELPER_VA - (SKY_FLASH_CALL_VA + 5))
    sky_orig = bytes.fromhex('89f2c1e208')  # mov edx,esi; shl edx,8
    cur = bytes(data[SKY_FLASH_CALL_VA - 0x400000:SKY_FLASH_CALL_VA - 0x400000 + 5])
    assert cur in (sky_orig, sky_call), (hex(SKY_FLASH_CALL_VA), cur.hex())
    data[SKY_FLASH_CALL_VA - 0x400000:SKY_FLASH_CALL_VA - 0x400000 + 5] = sky_call
    ob_call = b'\xe8' + struct.pack('<i', OB_FIRE_FX_VA - (OB_FIRE_CALL_VA + 5))
    cur = bytes(data[OB_FIRE_CALL_VA - 0x400000:OB_FIRE_CALL_VA - 0x400000 + 5])
    if cur != ob_call:
        assert cur[0] == 0xE8 and (OB_FIRE_CALL_VA + 5 + struct.unpack_from('<i', cur, 1)[0]) == SOUND_VA, cur.hex()
        data[OB_FIRE_CALL_VA - 0x400000:OB_FIRE_CALL_VA - 0x400000 + 5] = ob_call
    return blobs

# 前缀742字节事故遗留：这些地址曾被错误写入钩子/覆盖了导入名，打补丁前从底包恢复
STRAY_RESTORE = [(0x5DF5A, 5), (0x16847F, 5), (0x16EF99, 5), (0x17500D, 5), (0x1EA01A, 5)]

def patch_file(path):
    data = bytearray(open(path, 'rb').read())
    bakpath = path + '.bak'
    if os.path.exists(bakpath):
        base = open(bakpath, 'rb').read()
        for off, n in STRAY_RESTORE:
            data[off:off + n] = base[off:off + n]
    orig_len = len(data)
    apply_patch(data)
    assert len(data) in (orig_len, orig_len + (OBK_ALLOC_SIZE - 0x1000)) and data[:2] == b'MZ', \
        ('patch changed exe size/header', hex(orig_len), hex(len(data)))
    try:
        with open(path, 'wb') as f: f.write(data)
    except PermissionError:
        bak = path + '.running'
        if os.path.exists(bak):
            try: os.remove(bak)
            except PermissionError: bak = path + '.running2'
        os.rename(path, bak)
        with open(path, 'wb') as f: f.write(data)
    return data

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
    snap = k32.CreateToolhelp32Snapshot(0x2, 0); pe = PE32W(); pe.dwSize = ctypes.sizeof(pe)
    ok = k32.Process32FirstW(snap, ctypes.byref(pe)); pids = []
    while ok:
        nm = pe.szExeFile.lower()
        if nm.startswith('joey_pc_cn.exe') or any(k in pe.szExeFile for k in ('全卡档', '从零收集', '我的进度')):
            pids.append(pe.th32ProcessID)
        ok = k32.Process32NextW(snap, ctypes.byref(pe))
    k32.CloseHandle(snap)
    if pids:
        print('[LIVE] 检测到游戏仍在运行 pid', pids, '，已跳过内存热更以免线程执行半截补丁崩溃；请完全退出游戏后重跑本脚本')
        return False
    return False

def write_exe(path, data):
    try:
        with open(path, 'wb') as f: f.write(data)
    except PermissionError:
        bak = path + '.running'
        if os.path.exists(bak):
            try: os.remove(bak)
            except PermissionError: bak = path + '.running2'
        os.rename(path, bak)
        with open(path, 'wb') as f: f.write(data)

def sync_mode_exes(game_dir, patched_data):
    """把 joey_pc_cn.exe 的最新补丁同步到全能启动器实际启动的各模式 exe。
    模式 exe 与 joey_pc_cn.exe 的底包只差存档模式相关字节，保留这些字节即可。"""
    jb = os.path.join(game_dir, 'joey_pc_cn.exe.bak')
    if not os.path.exists(jb): return
    jbase = open(jb, 'rb').read()
    for name in sorted(os.listdir(game_dir)):
        if not name.endswith('.exe') or name in ('joey_pc_cn.exe', '开始游戏.exe'):
            continue
        mb = os.path.join(game_dir, name + '.bak')
        if not os.path.exists(mb): continue
        mbase = open(mb, 'rb').read()
        if len(mbase) != len(jbase): continue
        out = bytearray(patched_data)
        conflicts = []
        # PE 头里被“追加 .obk 节”改过的字段（节数、SizeOfImage、.obk 节表项）必须保留 patched_data 的新值，
        # 不能被各模式底包里旧的同位置字节覆盖。
        patched_header = {i for i in range(min(0x1000, len(jbase))) if patched_data[i] != jbase[i]}
        for i in range(len(jbase)):
            if jbase[i] != mbase[i]:
                if i in patched_header:
                    continue
                if out[i] != jbase[i]: conflicts.append(i)
                out[i] = mbase[i]
        assert not conflicts, (name, [hex(x) for x in conflicts[:10]])
        write_exe(os.path.join(game_dir, name), out)
        print('[MODE OK]', os.path.basename(game_dir), name)

def main():
    blobs = build_all()
    print('sizes:', ', '.join(f'{va-EXT_SEC_VA:#x}:{len(b)}' for va,b in sorted(blobs.items())))
    for g in GAMES:
        p = os.path.join(ROOT, g, 'joey_pc_cn.exe')
        data = patch_file(p)
        sync_mode_exes(os.path.join(ROOT, g), data)
        print('[OK]', g)
    live_patch_running()

if __name__ == '__main__':
    main()
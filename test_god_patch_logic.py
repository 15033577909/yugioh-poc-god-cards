"""三幻神补丁回归自测脚本（直接跑已写入 exe 的真实机器码，不靠手点游戏）。

用法：
    cd "C:\\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
    python test_god_patch_logic.py

依赖：pip install unicorn
当前覆盖：
  1. 天空龙被死苏特殊召唤后，攻击宣言(0x33)不再被误当成回合结束而解放送墓
  2. 同一次特殊召唤到回合结束(阶段5)仍会正常送墓，且只送一次
  3. 翼神龙特殊召唤后，每帧轮询在 24 帧后自动弹出复活询问（不依赖 PLACE_RA）
  4. 复活询问选「是」：LP 支付到 100，攻/守增加 LP-100；真实 HUD 对象同步为 100 且不二次扣 LP
  5. 复活询问选「否」：进入普通翼神龙效果询问
  6. LP<=1000 时神之火焰拒绝发动，不会把 LP 扣到 0
"""
import os
import struct
import sys

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
    UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP, UC_X86_REG_ESP,
    UC_X86_REG_EIP,
)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from patch_ra_effects import (
    ROOT, GAMES, SOUND_VA, ENQ_VA, ENQ_WRAP_VA, SPECIAL_HELPER_VA,
    END_HELPER_VA, OB_TICK_VA, OB_PROMPT_TICK_VA, OB_CHOICE_VA, PROMPT_YES_VA,
    RA_BOOST_VA, LP_ANIM_VA, CLEAR_RA_VA, HAS_RA_TARGET_VA,
    LOG_VA, TRAP_FILTER_VA, RA_CAP2_VA, SLOT2ID_VA,
    FIELD_P1_BASE, FIELD_ZONE_STRIDE, ACTIVE_PLAYER, PHASE_WORD, LP_P1,
    RA_ATAK, RA_ADEV, RA_ACTIVE, RA_OWNER, RA_NORMAL, RA_REVIVED,
    PROMPT_CARD, OB_PEND_FRAME, OB_PEND_ZONE, OB_IDLE_CNT,
    REVIVED_MASK, RA_REVIVE_TEXT_VA, RA_PROMPT_TEXT_VA,
    RA_AUTO_FRAMES, CLR_PEND_VA,
)
import patch_ra_effects as P
import patch_obelisk_effect as OE

IMAGE_BASE = 0x400000
IMAGE_SIZE = 0x660000
STACK_BASE = 0x200000
STACK_SIZE = 0x100000
STACK_TOP = 0x2F0000
SENTINEL = 0x100000  # 放一条 nop，函数 ret 到这里即停止
FAKE_HUD_BASE = 0x300000  # 测试用假 UI 对象基址（[0x5F3280] 指向它）

SLOT_TO_CARD = {0x3B7: 0x9D3, 0x454: 0x776, 0x456: 0x778}


def load_image(path):
    """返回 (data, sections)，sections 为 (va, bytes)。"""
    data = open(path, "rb").read()
    lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, lfanew + 6)[0]
    opt_size = struct.unpack_from("<H", data, lfanew + 20)[0]
    off = lfanew + 24 + opt_size
    sections = []
    for _ in range(nsec):
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
        chunk = data[rawptr:rawptr + rawsize]
        if chunk:
            sections.append((IMAGE_BASE + vaddr, chunk))
        off += 40
    return data, sections


class Harness:
    def __init__(self, exe_path, cap2_stub=True, trap_filter_stub=True):
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        self.uc.mem_map(IMAGE_BASE, IMAGE_SIZE)
        self.uc.mem_map(STACK_BASE, STACK_SIZE)
        self.uc.mem_map(SENTINEL, 0x1000)
        self.uc.mem_map(FAKE_HUD_BASE, 0x1000)
        self.uc.mem_write(SENTINEL, b"\x90")
        _, sections = load_image(exe_path)
        for va, chunk in sections:
            self.uc.mem_write(va, chunk)

        self.enq_calls = []
        self.sound_calls = []
        self.choice_calls = []
        self.trap_lookup_ret = 0
        self.card_type_map = {}
        self.card_stats = {}
        self.cap2_stub = cap2_stub
        self.trap_filter_stub = trap_filter_stub
        self._install_stubs()

    # ---------- 内存/寄存器小工具 ----------
    def w8(self, addr, val):
        self.uc.mem_write(addr, struct.pack("<B", val & 0xFF))

    def w16(self, addr, val):
        self.uc.mem_write(addr, struct.pack("<H", val & 0xFFFF))

    def w32(self, addr, val):
        self.uc.mem_write(addr, struct.pack("<I", val & 0xFFFFFFFF))

    def r8(self, addr):
        return self.uc.mem_read(addr, 1)[0]

    def r16(self, addr):
        return struct.unpack("<H", self.uc.mem_read(addr, 2))[0]

    def r32(self, addr):
        return struct.unpack("<I", self.uc.mem_read(addr, 4))[0]

    def set_phase(self, phase):
        self.w8(PHASE_WORD, (phase & 7) << 1)

    def put_monster(self, zone, slot, flags=2, owner=1):
        base = FIELD_P1_BASE if owner else 0xA55D74
        addr = base + zone * FIELD_ZONE_STRIDE
        self.w16(addr, slot)
        self.w8(addr + 6, flags)
        return addr

    def clear_vars(self):
        for a in (REVIVED_MASK, RA_ATAK, RA_ADEV, RA_ACTIVE, RA_OWNER,
                  RA_NORMAL, RA_REVIVED, PROMPT_CARD, OB_PEND_FRAME,
                  OB_PEND_ZONE, OB_IDLE_CNT):
            self.w32(a, 0)
        self.w32(0x5F3280, 0)
        self.w8(0xA53774, 0)
        self.w8(0xA558B4, 0)

    # ---------- 桩函数 ----------
    def _pop_ret(self):
        esp = self.uc.reg_read(UC_X86_REG_ESP)
        ret = self.r32(esp)
        self.uc.reg_write(UC_X86_REG_ESP, esp + 4)
        self.uc.reg_write(UC_X86_REG_EIP, ret)

    def _install_stubs(self):
        def hook_plain(uc, addr, size, user):
            # 调用方自己 add esp 清参数，这里只 ret
            self._pop_ret()

        def hook_log(uc, addr, size, user):
            self._pop_ret()

        def hook_trap_filter(uc, addr, size, user):
            self.uc.reg_write(UC_X86_REG_EAX, 0)
            self._pop_ret()

        def hook_ra_cap2(uc, addr, size, user):
            self._pop_ret()

        def hook_slot2id(uc, addr, size, user):
            esp = self.uc.reg_read(UC_X86_REG_ESP)
            slot = self.r32(esp + 4) & 0xFFFF
            self.uc.reg_write(UC_X86_REG_EAX, SLOT_TO_CARD.get(slot, 0))
            self._pop_ret()

        def hook_enq(uc, addr, size, user):
            esp = self.uc.reg_read(UC_X86_REG_ESP)
            args = [self.r32(esp + 4 + 4 * i) for i in range(4)]
            self.enq_calls.append(args)
            self._pop_ret()

        def hook_choice(uc, addr, size, user):
            self.choice_calls.append(self.uc.reg_read(UC_X86_REG_EAX))
            self._pop_ret()

        def hook_sound(uc, addr, size, user):
            esp = self.uc.reg_read(UC_X86_REG_ESP)
            self.sound_calls.append(self.r32(esp + 4))
            self._pop_ret()

        def hook_trap_lookup(uc, addr, size, user):
            self.uc.reg_write(UC_X86_REG_EAX, self.trap_lookup_ret)
            self._pop_ret()

        def hook_card_type(uc, addr, size, user):
            esp = self.uc.reg_read(UC_X86_REG_ESP)
            slot = self.r32(esp + 4) & 0xFFFF
            self.uc.reg_write(UC_X86_REG_EAX, self.card_type_map.get(slot, 0))
            self._pop_ret()

        def hook_card_stat(uc, addr, size, user, which):
            esp = self.uc.reg_read(UC_X86_REG_ESP)
            slot = self.r32(esp + 4) & 0xFFFF
            atk, df = self.card_stats.get(slot, (0, 0))
            self.uc.reg_write(UC_X86_REG_EAX, atk if which == 0 else df)
            self._pop_ret()

        stubs = {
            LOG_VA: hook_log,
            SLOT2ID_VA: hook_slot2id,
            ENQ_VA: hook_enq,
            OB_CHOICE_VA: hook_choice,
            SOUND_VA: hook_sound,
            P.TRAP_LOOKUP_VA: hook_trap_lookup,
            0x402740: hook_card_type,
            P.OVERLAY_LAUNCH_VA: hook_plain,
            P.HL_ADD_VA: hook_plain,
            P.HL_DEL_VA: hook_plain,
            P.LOG13_VA: hook_plain,
            P.SHOW_KOOKA_VA: hook_plain,
        }
        if self.cap2_stub:
            stubs[RA_CAP2_VA] = hook_ra_cap2
        if self.trap_filter_stub:
            stubs[TRAP_FILTER_VA] = hook_trap_filter
        for addr, cb in stubs.items():
            self.uc.hook_add(UC_HOOK_CODE, cb, begin=addr, end=addr)
        # 0x4027b0 / 0x402800：按卡槽取原本攻/守（RA 祭品合计测试用）
        self.uc.hook_add(UC_HOOK_CODE,
                         lambda uc, a, s, u: hook_card_stat(uc, a, s, u, 0),
                         begin=0x4027B0, end=0x4027B0)
        self.uc.hook_add(UC_HOOK_CODE,
                         lambda uc, a, s, u: hook_card_stat(uc, a, s, u, 1),
                         begin=0x402800, end=0x402800)

    # ---------- 调用整段真实代码 ----------
    def call_wrapper(self, v1, a1, a2, a3):
        esp = STACK_TOP
        self.w32(esp, SENTINEL)       # 假的返回地址
        self.w32(esp + 4, v1)
        self.w32(esp + 8, a1)
        self.w32(esp + 12, a2)
        self.w32(esp + 16, a3)
        self.uc.reg_write(UC_X86_REG_ESP, esp)
        # 原始 ENQ 钩子 0x5B9170 被改成 jmp ENQ_WRAP_VA；其结尾 jmp 0x5B9175
        self.uc.emu_start(ENQ_WRAP_VA, 0x5B9175, count=2_000_000)

    def call_func(self, entry, *, eax=0, ebx=0, ecx=0, edx=0, esi=0, edi=0,
                  until=SENTINEL):
        esp = STACK_TOP
        self.w32(esp, SENTINEL)
        self.uc.reg_write(UC_X86_REG_ESP, esp)
        self.uc.reg_write(UC_X86_REG_EAX, eax)
        self.uc.reg_write(UC_X86_REG_EBX, ebx)
        self.uc.reg_write(UC_X86_REG_ECX, ecx)
        self.uc.reg_write(UC_X86_REG_EDX, edx)
        self.uc.reg_write(UC_X86_REG_ESI, esi)
        self.uc.reg_write(UC_X86_REG_EDI, edi)
        self.uc.reg_write(UC_X86_REG_EBP, 0)
        self.uc.emu_start(entry, until, count=2_000_000)


def expect(cond, msg):
    if not cond:
        raise AssertionError(msg)


def run_tests(exe_path):
    tag = os.path.relpath(exe_path, ROOT)

    # --- 1. 天空龙死苏后攻击：不能被当回合结束解放送墓 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.set_phase(4)  # 战斗阶段
    h.w8(ACTIVE_PLAYER, 1)
    h.put_monster(0, 0x3B7)  # 我方 zone0 表侧天空龙

    # 特殊召唤天空龙（死苏等 0xE6, a3=4）→ 应打上复活待送墓标记
    h.call_wrapper(0x80E6, 0x9D3, 0, 4)
    expect(h.r32(REVIVED_MASK) == 0x1,
           f"特殊召唤天空龙后 REVIVED_MASK 应为 1，实际 {h.r32(REVIVED_MASK):#x}")
    expect(h.enq_calls == [], f"特殊召唤本身不应入队送墓动作，实际 {h.enq_calls}")

    # 攻击宣言 0x33（旧 bug 就是这里被误当成回合结束）
    h.call_wrapper(0x8033, 0, 1, 1)
    expect(h.enq_calls == [],
           f"攻击宣言 0x33 不应解放/送墓天空龙，实际入队 {h.enq_calls}")
    expect(h.r32(REVIVED_MASK) == 0x1,
           "攻击宣言后复活送墓标记不应被清掉")

    # 战斗伤害动作 0x35 同样不应送墓
    h.call_wrapper(0x8035, 0, 1, 0)
    expect(h.enq_calls == [], f"战斗伤害 0x35 不应送墓，实际 {h.enq_calls}")

    # --- 2. 回合结束阶段仍应正常送墓，且只送一次 ---
    h.set_phase(5)  # 结束阶段
    h.call_wrapper(0x0002, 0, 0, 0)
    acts = [c[0] for c in h.enq_calls]
    expect(acts == [0x8057, 0x8095],
           f"结束阶段应入队 0x8057+0x8095 解放送墓，实际 {list(map(hex, acts))}")
    expect([c[1] for c in h.enq_calls] == [0, 0],
           f"解放送墓应针对 zone0，实际 {h.enq_calls}")
    expect(h.r32(REVIVED_MASK) == 0, "送墓后应清空 REVIVED_MASK")
    h.call_wrapper(0x0002, 0, 0, 0)
    expect(len(h.enq_calls) == 2, "同一只天空龙不能重复入队送墓")

    # --- 3. 翼神龙特殊召唤：仅靠真实特殊召唤入队 + 每帧轮询，自动排入复活询问 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.w32(RA_ATAK, 123)
    h.w32(RA_ADEV, 456)
    h.w16(LP_P1, 6000)
    h.w8(ACTIVE_PLAYER, 1)
    h.put_monster(2, 0x456, flags=2, owner=1)
    h.call_wrapper(0x80E6, 0x778, 0, 4)         # 真实特殊召唤入队（special_helper 标记复活）
    expect(h.r32(RA_REVIVED) == 1, "特殊召唤翼神龙后应设置 RA_REVIVED")
    expect(h.r32(RA_ACTIVE) == 1 and h.r32(RA_OWNER) == 1, "复活状态未激活")
    expect(h.r32(RA_ATAK) == 0 and h.r32(RA_ADEV) == 0, "复活应把攻/守清零")
    expect(h.r32(PROMPT_CARD) == 0 and h.r32(OB_PEND_FRAME) == 0,
           "排入询问前应由轮询自动挂起")
    for _ in range(RA_AUTO_FRAMES + 1):
        h.call_func(OB_TICK_VA)
    expect(h.choice_calls == [RA_REVIVE_TEXT_VA],
           f"轮询应在 {RA_AUTO_FRAMES} 帧后弹出复活询问框，实际 choice={h.choice_calls}")
    expect(h.r32(OB_PEND_ZONE) == 2, f"应识别在 zone2，实际 {h.r32(OB_PEND_ZONE)}")
    expect(h.r32(PROMPT_CARD) == 2, "弹框后 PROMPT_CARD 应为 2")
    expect(h.r32(OB_PEND_FRAME) == 0xFFFFFFFF, "弹框后帧计数应为 -1")

    # --- 3b. 不经过 PLACE_RA：特殊召唤入队后翼神龙已在场，只靠每帧轮询也能自动排入询问 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.w16(LP_P1, 6000)
    h.w8(ACTIVE_PLAYER, 1)
    h.put_monster(1, 0x456, flags=2, owner=1)  # 复活后的翼神龙已在 zone1
    h.call_wrapper(0x80E6, 0x778, 0, 4)         # 特殊召唤翼神龙入队（只跑 special_helper）
    expect(h.r32(RA_REVIVED) == 1, "特殊召唤翼神龙后 RA_REVIVED 应为 1")
    expect(h.r32(PROMPT_CARD) == 0 and h.r32(OB_PEND_FRAME) == 0,
           "落场前不应提前挂起询问")
    for _ in range(RA_AUTO_FRAMES + 1):
        h.call_func(OB_TICK_VA)
    expect(h.choice_calls == [RA_REVIVE_TEXT_VA],
           f"轮询兜底应在 {RA_AUTO_FRAMES} 帧后弹出复活询问，实际 choice={h.choice_calls}")
    expect(h.r32(OB_PEND_ZONE) == 1, f"轮询兜底应识别 zone1，实际 {h.r32(OB_PEND_ZONE)}")
    # 对话框关闭后选“是”：LP 到 100，攻/守 = LP-100
    h.w8(0xA558B4, 1)
    h.call_func(OB_TICK_VA)
    expect(h.r16(LP_P1) == 100, f"复活支付后 LP 应到 100，实际 {h.r16(LP_P1)}")
    expect(h.r32(RA_ATAK) == 5900 and h.r32(RA_ADEV) == 5900,
           f"攻/守应各 +5900，实际 {h.r32(RA_ATAK)}/{h.r32(RA_ADEV)}")

    # --- 3c. 待判定状态被中途清掉后，下一帧仍会自动重新排入 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.w8(ACTIVE_PLAYER, 1)
    h.put_monster(4, 0x456, flags=2, owner=1)
    h.call_wrapper(0x80E6, 0x778, 0, 4)
    h.call_func(OB_TICK_VA)  # 首次扫描并挂起
    expect(h.r32(OB_PEND_FRAME) > 0 and h.r32(PROMPT_CARD) == 2, "首次扫描应挂起复活询问")
    h.call_func(CLR_PEND_VA)  # 模拟点击别处把待判定清掉
    for _ in range(RA_AUTO_FRAMES + 1):
        h.call_func(OB_TICK_VA)
    expect(h.choice_calls == [RA_REVIVE_TEXT_VA],
           f"清掉待判定后应自动重排并弹框，实际 choice={h.choice_calls}")
    expect(h.r32(OB_PEND_ZONE) == 4, f"应保持正确 zone4，实际 {h.r32(OB_PEND_ZONE)}")

    # --- 4. 复活询问选「是」：LP 到 100，攻/守 = 原 LP - 100 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.w16(LP_P1, 6000)
    h.w32(RA_ATAK, 0)
    h.w32(RA_ADEV, 0)
    h.w32(RA_REVIVED, 1)
    h.w32(PROMPT_CARD, 2)
    h.w32(OB_PEND_ZONE, 2)
    h.w32(OB_PEND_FRAME, 0xFFFFFFFF)
    h.w8(0xA558B4, 1)  # 原生选择框选“是”
    h.w8(ACTIVE_PLAYER, 1)
    h.call_func(OB_TICK_VA)
    expect(h.r16(LP_P1) == 100, f"选是后 LP 应到 100，实际 {h.r16(LP_P1)}")
    expect(h.r32(RA_ATAK) == 5900 and h.r32(RA_ADEV) == 5900,
           f"攻/守应各 +5900，实际 {h.r32(RA_ATAK)}/{h.r32(RA_ADEV)}")
    expect(h.r32(RA_REVIVED) == 0, "支付后应清 RA_REVIVED")
    expect(h.r32(PROMPT_CARD) == 0, "处理完应清 PROMPT_CARD")

    # --- 4b. 真实 LP_ANIM/HUD 同步：同步显示对象但不二次扣 LP；复活支付后 HUD 显示 100 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.w16(LP_P1, 6000)
    h.w32(0x5F3280, FAKE_HUD_BASE)
    obj = FAKE_HUD_BASE + 0xEA8  # 玩家索引 1
    h.w32(obj + 0x20, 1)
    h.w32(obj + 0x24, 6100)      # 模拟界面上残留的旧显示值
    h.w32(obj + 0x28, -999)
    h.w8(obj + 0x30, 1)
    h.w32(obj + 0x34, 0)
    h.w32(obj + 0x3C, 5)
    h.w32(RA_ATAK, 0)
    h.w32(RA_ADEV, 0)
    h.w32(RA_REVIVED, 1)
    h.call_func(RA_BOOST_VA)
    expect(h.r16(LP_P1) == 100, f"复活支付后 LP 应到 100，实际 {h.r16(LP_P1)}")
    expect(h.r32(obj + 0x24) == 100,
           f"真实 HUD 对象 +0x24 应同步为 100，实际 {h.r32(obj + 0x24)}")
    expect(h.r32(obj + 0x28) == 0 and h.r8(obj + 0x30) == 0 and h.r32(obj + 0x3C) == 0,
           "应清空 HUD 对象残留滚动状态")
    expect(h.r32(obj + 0x34) == 0x100, "HUD 对象滚动速度应复位为 0x100")
    expect(h.r32(RA_ATAK) == 5900 and h.r32(RA_ADEV) == 5900,
           f"攻/守应各 +5900，实际 {h.r32(RA_ATAK)}/{h.r32(RA_ADEV)}")
    expect(h.sound_calls == [9], f"支付应播放受伤音 9，实际 {h.sound_calls}")
    # 直接测 LP_ANIM：已手动扣到 1000 后再调用，绝不能把 LP_P1 再扣一次
    h.w16(LP_P1, 1000)
    h.w32(obj + 0x24, 5000)
    h.sound_calls.clear()
    h.call_func(LP_ANIM_VA)
    expect(h.r16(LP_P1) == 1000,
           f"LP_ANIM 不应修改实际 LP（防二次扣血），实际 {h.r16(LP_P1)}")
    expect(h.r32(obj + 0x24) == 1000,
           f"LP_ANIM 应把 HUD 同步为实际 LP 1000，实际 {h.r32(obj + 0x24)}")
    expect(h.sound_calls == [9], f"LP_ANIM 应播放受伤音 9，实际 {h.sound_calls}")
    # LP=100 时再次复活支付应拒绝
    h.w16(LP_P1, 100)
    h.w32(RA_ATAK, 0)
    h.w32(RA_ADEV, 0)
    h.sound_calls.clear()
    h.call_func(RA_BOOST_VA)
    expect(h.r16(LP_P1) == 100 and h.r32(RA_ATAK) == 0 and h.r32(RA_ADEV) == 0,
           "LP<=100 时应拒绝支付，不扣 LP 不加攻守")
    expect(h.sound_calls == [2], f"拒绝时应播放音效 2，实际 {h.sound_calls}")

    # --- 5. 复活询问选「否」：进入普通翼神龙效果询问 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.w32(RA_REVIVED, 1)
    h.w32(PROMPT_CARD, 2)
    h.w32(OB_PEND_ZONE, 2)
    h.w32(OB_PEND_FRAME, 0xFFFFFFFF)
    h.w8(0xA558B4, 0)  # 选“否”
    h.w8(ACTIVE_PLAYER, 1)
    h.call_func(OB_TICK_VA)
    expect(h.choice_calls == [RA_PROMPT_TEXT_VA],
           f"选否后应弹普通效果询问，实际 choice={h.choice_calls}")
    expect(h.r32(PROMPT_CARD) == 1 and h.r32(RA_REVIVED) == 0,
           f"选否后应切到普通询问，实际 P={h.r32(PROMPT_CARD)} rev={h.r32(RA_REVIVED)}")
    expect(h.r32(OB_PEND_FRAME) == 0xFFFFFFFF, "二次询问应保持待响应状态")

    # --- 6. LP=1000 时神之火焰拒绝发动，不扣 LP ---
    h = Harness(exe_path)
    h.clear_vars()
    h.w16(LP_P1, 1000)
    h.w32(PROMPT_CARD, 1)
    h.call_func(PROMPT_YES_VA)
    expect(h.r16(LP_P1) == 1000, "LP<=1000 时不应支付 LP")
    expect(h.sound_calls == [2], f"拒绝时应播放失败音效 2，实际 {h.sound_calls}")

    print(f"[PASS] {tag}: 攻击不误送墓 / 结束阶段送墓 / 翼神龙复活询问全链路")


def run_obelisk_and_other_cards_tests(exe_path):
    tag = os.path.relpath(exe_path, ROOT)
    OE.build_blob()

    # --- 7. 巨神兵被死苏复活：攻击不送墓，结束阶段正常送墓 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.set_phase(2)
    h.w8(ACTIVE_PLAYER, 1)
    h.put_monster(1, 0x454)  # 我方 zone1 表侧巨神兵
    h.call_wrapper(0x80E6, 0x776, 0, 4)
    expect(h.r32(REVIVED_MASK) == 0x2,
           f"特殊召唤巨神兵后 REVIVED_MASK 应为 2，实际 {h.r32(REVIVED_MASK):#x}")
    h.set_phase(3)  # 战斗阶段
    h.call_wrapper(0x8033, 1, 1, 1)
    expect(h.enq_calls == [], f"巨神兵攻击宣言不应被解放送墓，实际 {h.enq_calls}")
    h.call_wrapper(0x8035, 1, 1, 0)
    expect(h.enq_calls == [], f"巨神兵战斗伤害时不应被解放送墓，实际 {h.enq_calls}")
    h.set_phase(5)  # 结束阶段
    h.call_wrapper(0x0002, 0, 0, 0)
    acts = [c[0] for c in h.enq_calls]
    expect(acts == [0x8057, 0x8095],
           f"结束阶段巨神兵应正常解放送墓，实际 {list(map(hex, acts))}")
    expect([c[1] for c in h.enq_calls] == [1, 1],
           f"巨神兵送墓应针对 zone1，实际 {h.enq_calls}")
    expect(h.r32(REVIVED_MASK) == 0, "巨神兵送墓后应清 REVIVED_MASK")

    # --- 8. 巨神兵点击效果：18 帧后弹原生询问框，「是」进效果，「否」变表示形式 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.w8(ACTIVE_PLAYER, 1)
    h.w32(PROMPT_CARD, 0)
    h.w32(OB_PEND_FRAME, P.OB_DOUBLE_FRAMES)
    h.w32(OB_PEND_ZONE, 2)
    for _ in range(P.OB_DOUBLE_FRAMES):
        h.call_func(OB_TICK_VA)
    expect(h.choice_calls == [P.OB_PROMPT_TEXT_VA],
           f"巨神兵单击应弹效果询问框，实际 {h.choice_calls}")
    expect(h.r32(OB_PEND_FRAME) == 0xFFFFFFFF, "巨神兵弹框后状态应为 -1")

    # 选「是」→ 进入巨神兵选2只祭品状态，PROMPT_CARD 清0
    h.w32(OB_PEND_FRAME, 0xFFFFFFFF)
    h.w32(PROMPT_CARD, 0)
    h.w32(OB_PEND_ZONE, 2)
    h.w32(P.OB_MODE_T, 0)
    h.w32(P.OB_SELMARK_T, 0)
    h.set_phase(2)
    h.w8(0xA558B4, 1)
    h.call_func(OB_TICK_VA)
    expect(h.r32(P.OB_MODE_T) == 1, "巨神兵选是后应进入选祭品状态 MODE=1")
    expect(h.r32(OE.SEL1_T) == 0xFFFFFFFF and h.r32(OE.SEL2_T) == 0xFFFFFFFF,
           "巨神兵开始选祭品时 SEL1/SEL2 应初始化为 -1")
    expect(h.r32(OE.OBZONE_T) == 2, f"巨神兵应在 zone2，实际 {h.r32(OE.OBZONE_T)}")
    expect(h.r32(P.OB_SELMARK_T) == h.r32(PHASE_WORD),
           "巨神兵选祭品应记录当前阶段标记")
    expect(h.r32(PROMPT_CARD) == 0, "巨神兵选是后应清 PROMPT_CARD")

    # 选两只祭品 → 入队两只祭品解放+送墓，并破坏对方全场怪兽
    h = Harness(exe_path)
    h.clear_vars()
    h.w32(P.OB_MODE_T, 0)
    h.w32(P.OB_SELMARK_T, 0)
    h.set_phase(2)
    h.w8(ACTIVE_PLAYER, 1)
    h.put_monster(0, 0x454, owner=1)  # 我方巨神兵
    h.put_monster(1, 0x111, owner=1)  # 我方祭品1
    h.put_monster(2, 0x112, owner=1)  # 我方祭品2
    h.put_monster(0, 0x201, owner=0)  # 对方怪兽1
    h.put_monster(1, 0x202, owner=0)  # 对方怪兽2
    h.call_func(OE.START_VA, eax=0)
    expect(h.r32(P.OB_MODE_T) == 1 and h.r32(OE.OBZONE_T) == 0, "巨神兵选祭品启动异常")
    h.call_func(OE.SEL_VA, edx=1)
    expect(h.r32(OE.SEL1_T) == 1 and h.enq_calls == [], "选第一只祭品不应立刻入队动作")
    h.call_func(OE.SEL_VA, edx=2)
    expect(h.enq_calls[:4] == [
        [0x8057, 1, 0, 0], [0x8095, 1, 0, 0],
        [0x8057, 2, 0, 0], [0x8095, 2, 0, 0],
    ], f"巨神兵选满2祭品应解放 zone1/zone2：{h.enq_calls[:4]}")
    kills = h.enq_calls[4:]
    expect([k[0] for k in kills] == [0x79, 0x79] and sorted(k[1] for k in kills) == [0, 1],
           f"巨神兵应破坏对方 zone0/zone1：{kills}")
    expect(h.r32(P.OB_MODE_T) == 0 and h.r32(OE.SEL1_T) == 0xFFFFFFFF,
           "选中2只祭品后应清空选祭品状态")

    # 选「否」→ 入队 0x807F 变更表示形式
    h = Harness(exe_path)
    h.clear_vars()
    h.w32(PROMPT_CARD, 0)
    h.w32(OB_PEND_FRAME, 0xFFFFFFFF)
    h.w32(OB_PEND_ZONE, 2)
    h.w8(0xA558B4, 0)
    h.w8(ACTIVE_PLAYER, 1)
    h.call_func(OB_TICK_VA)
    expect(h.enq_calls == [[0x807F, 2, 0, 0]],
           f"巨神兵选否应入队 0x807F zone2，实际 {h.enq_calls}")

    # --- 9. CPU 巨神兵自动清场：解放2只怪兽并破坏玩家表侧怪兽，一回合只发一次 ---
    h = Harness(exe_path)
    h.clear_vars()
    h.w32(P.OB_AI_ARM, 0)
    h.w32(P.OB_AI_ZONE, 0xFFFFFFFF)
    h.w32(P.OB_AI_C1, 0xFFFFFFFF)
    h.w32(P.OB_AI_C2, 0xFFFFFFFF)
    h.w8(ACTIVE_PLAYER, 0)  # CPU 回合
    h.set_phase(2)
    h.put_monster(0, 0x454, owner=0)  # CPU 巨神兵
    h.put_monster(1, 0x111, owner=0)
    h.put_monster(3, 0x112, owner=0)
    h.put_monster(0, 0x201, owner=1)  # 玩家表侧目标
    h.put_monster(1, 0x202, owner=1)
    h.put_monster(2, 0x203, flags=0, owner=1)  # 里侧不是目标
    h.call_func(P.OB_AI_TICK_VA)
    expect(len(h.enq_calls) == 6, f"CPU 巨神兵应入队6个动作，实际 {h.enq_calls}")
    expect(h.enq_calls[:4] == [
        [0x57, 1, 0, 0], [0x95, 1, 0, 0],
        [0x57, 3, 0, 0], [0x95, 3, 0, 0],
    ], f"CPU 巨神兵解放祭品动作异常：{h.enq_calls[:4]}")
    kills = h.enq_calls[4:]
    expect([k[0] for k in kills] == [0x79, 0x79],
           f"CPU 巨神兵应破坏两只表侧怪兽，实际 {kills}")
    expect(sorted(k[1] for k in kills) == [0, 1],
           f"应只破坏玩家 zone0/zone1，实际 {kills}")
    expect(h.r32(P.OB_AI_ARM) == 1, "CPU 巨神兵发动后应置已发动标记")
    h.call_func(P.OB_AI_TICK_VA)
    expect(len(h.enq_calls) == 6, "同一回合不应重复发动巨神兵效果")
    h.w8(ACTIVE_PLAYER, 1)
    h.call_func(P.OB_AI_TICK_VA)
    expect(h.r32(P.OB_AI_ARM) == 0, "回到玩家回合应清 CPU 巨神兵发动标记")

    # --- 10. 天空龙攻守=自己手牌数×1000（直接跑 0x56DE78 处的加法洞）---
    def sky_atk_for(owner, hand_count):
        hh = Harness(exe_path)
        esi = 0xD44 if owner == 1 else 0
        hand_addr = esi + 0xA55D68
        hh.w8(hand_addr, hand_count)
        esp = STACK_TOP
        hh.w32(esp + 0x18, 0)
        hh.uc.reg_write(UC_X86_REG_ESP, esp)
        hh.uc.reg_write(UC_X86_REG_ESI, esi)
        hh.uc.reg_write(UC_X86_REG_EAX, 0x9D3)
        # 洞从 0x5D9A3E 开始，结尾跳到 0x56E41E
        hh.uc.emu_start(0x5D9A3E, 0x56E41E, count=100000)
        ebx = hh.uc.reg_read(UC_X86_REG_EBX)
        stack_val = hh.r32(esp + 0x18)
        return ebx, stack_val

    for owner, hand in ((1, 4), (1, 0), (0, 2), (0, 1)):
        ebx, stack_val = sky_atk_for(owner, hand)
        expect(ebx == hand * 1000 and stack_val == hand * 1000,
               f"天空龙 owner={owner} 手牌{hand} 应={hand*1000}，实际 ebx={ebx} stack={stack_val}")

    # --- 11. 翼神龙通常3祭品召唤：捕获3只祭品原本攻/守合计（玩家/CPU）---
    stats = {0x111: (1500, 1000), 0x112: (1000, 500), 0x113: (800, 800)}
    h = Harness(exe_path, cap2_stub=False)
    h.clear_vars()
    h.card_stats = dict(stats)
    h.w32(P.RA_PEND_OWNER, 0xFFFFFFFF)
    h.w32(P.RA_PEND_COUNT, 0)
    h.w32(P.RA_PEND_ATAK, 0)
    h.w32(P.RA_PEND_ADEV, 0)
    for z, slot in enumerate((0x111, 0x112, 0x113)):
        h.put_monster(z, slot, owner=1)
    h.call_wrapper(0x80E6, 0x778, 0, 2)
    expect(h.r32(P.RA_PEND_OWNER) == 1,
           f"翼神龙3祭品召唤应记录 PEND_OWNER=1，实际 {h.r32(P.RA_PEND_OWNER)}")
    for z in range(3):
        h.call_wrapper(0x8057, z, 0, 0)
    expect(h.r32(RA_ATAK) == 3300 and h.r32(RA_ADEV) == 2300,
           f"玩家翼神龙祭品合计应为 3300/2300，实际 {h.r32(RA_ATAK)}/{h.r32(RA_ADEV)}")
    expect(h.r32(RA_ACTIVE) == 1 and h.r32(RA_OWNER) == 1 and h.r32(RA_NORMAL) == 1,
           "翼神龙通常召唤后应激活 RA_ACTIVE/OWNER/NORMAL")
    expect(h.r32(RA_REVIVED) == 0, "通常召唤后 RA_REVIVED 应为0")
    expect(h.r32(P.RA_PEND_OWNER) == 0xFFFFFFFF and h.r32(P.RA_PEND_COUNT) == 0,
           "祭品捕获完成后应复位 pending 状态")

    h = Harness(exe_path, cap2_stub=False)
    h.clear_vars()
    h.card_stats = dict(stats)
    h.w32(P.RA_PEND_OWNER, 0xFFFFFFFF)
    for z, slot in enumerate((0x111, 0x112, 0x113)):
        h.put_monster(z, slot, owner=0)
    h.call_wrapper(0x00E6, 0x778, 0, 2)
    for z in range(3):
        h.call_wrapper(0x0057, z, 0, 0)
    expect(h.r32(P.RA2_ATAK) == 3300 and h.r32(P.RA2_ADEV) == 2300,
           f"CPU翼神龙祭品合计应为 3300/2300，实际 {h.r32(P.RA2_ATAK)}/{h.r32(P.RA2_ADEV)}")
    expect(h.r32(P.RA2_ACTIVE) == 1 and h.r32(P.RA2_NORMAL) == 1,
           "CPU翼神龙通常召唤应激活 RA2_ACTIVE/NORMAL")
    expect(h.r32(RA_ATAK) == 0, "CPU翼神龙不应污染玩家翼神龙攻守")

    # --- 12. 三幻神魔陷/怪兽效果免疫：陷阱/怪兽效果不能破坏表侧神卡；魔法卡不拦截 ---
    h = Harness(exe_path, trap_filter_stub=False)
    h.clear_vars()
    h.put_monster(0, 0x3B7)  # 表侧天空龙 zone0
    h.put_monster(1, 0x111)  # 普通怪兽 zone1
    h.w32(P.TRAP_GUARD, 1)   # 当前是陷阱效果
    h.call_func(TRAP_FILTER_VA, ecx=0x8079, edx=0, esi=0, edi=0)
    expect(h.uc.reg_read(UC_X86_REG_EAX) == 1, "陷阱 0x79 破坏表侧神卡应被丢弃")
    h.call_func(TRAP_FILTER_VA, ecx=0x8079, edx=1, esi=0, edi=0)
    expect(h.uc.reg_read(UC_X86_REG_EAX) == 0, "陷阱 0x79 破坏普通怪兽不应被丢弃")
    h.w32(P.TRAP_GUARD, 0)
    h.call_func(TRAP_FILTER_VA, ecx=0x8079, edx=0, esi=0, edi=0)
    expect(h.uc.reg_read(UC_X86_REG_EAX) == 0, "非效果动作不应被免疫逻辑丢弃")

    # 0x72 根据卡类型设置 TRAP_GUARD：8=陷阱, 4..7=魔法, <4=怪兽
    for lookup_type, guard in ((8, 1), (1, 2), (4, 0)):
        h.trap_lookup_ret = lookup_type
        h.call_func(TRAP_FILTER_VA, ecx=0x0072, edx=0x1234, esi=0, edi=0)
        expect(h.r32(P.TRAP_GUARD) == guard,
               f"卡类型 {lookup_type} 应设 TRAP_GUARD={guard}，实际 {h.r32(P.TRAP_GUARD)}")
    # 怪兽效果(guard=2)破坏神卡同样被丢弃
    h.w32(P.TRAP_GUARD, 2)
    h.call_func(TRAP_FILTER_VA, ecx=0x8079, edx=0, esi=0, edi=0)
    expect(h.uc.reg_read(UC_X86_REG_EAX) == 1, "怪兽效果 0x79 破坏神卡应被丢弃")

    # 通用目标掩码过滤（0x576940 钩子）：陷阱/怪兽效果剔除神卡位，魔法不剔除
    def mask_after(card_type):
        hh = Harness(exe_path)
        hh.clear_vars()
        hh.put_monster(0, 0x454, owner=0)  # CPU神卡 zone0 (bit0)
        hh.put_monster(1, 0x111, owner=0)  # CPU普通怪兽 zone1 (bit1)
        hh.put_monster(0, 0x3B7, owner=1)  # 玩家神卡 zone0 (bit16)
        rec = 0x280000
        hh.w16(rec, 0x222)
        hh.card_type_map[0x222] = card_type
        esp = STACK_TOP
        hh.w32(esp + 4, rec)
        hh.w32(esp + 8, (1 << 0) | (1 << 1) | (1 << 16))
        hh.uc.reg_write(UC_X86_REG_ESP, esp)
        hh.uc.emu_start(P.MASK_FILTER_VA, P.MASK_FILTER_RETURN_VA, count=200000)
        return hh.r32(esp + 8)

    expect(mask_after(8) == (1 << 1),
           "陷阱效果目标掩码应剔除双方神卡位 bit0/bit16，只留普通怪兽 bit1")
    expect(mask_after(1) == (1 << 1),
           "怪兽效果目标掩码应剔除双方神卡位 bit0/bit16，只留普通怪兽 bit1")
    expect(mask_after(4) == ((1 << 0) | (1 << 1) | (1 << 16)),
           "魔法卡不应被目标掩码过滤")

    # --- 13. 卡牌底层数据（两套游戏都必须正确）---
    game = os.path.basename(os.path.dirname(exe_path))
    prop_path = os.path.join(ROOT, game, "Data", "bin#", "card_prop.bin")
    prop = open(prop_path, "rb").read()
    for slot, name, atk, df in (
        (951, "天空龙", 0, 0),
        (1108, "巨神兵", 4000, 4000),
        (1110, "翼神龙", 0, 0),
        (989, "模仿幻想师", 0, 0),
    ):
        v = struct.unpack_from("<I", prop, slot * 4)[0]
        got_atk = ((v >> 9) & 0x1FF) * 10
        got_def = (v & 0x1FF) * 10
        race = (v >> 20) & 0x1F
        expect(got_atk == atk and got_def == df,
               f"{game} {name} 底层攻守应为 {atk}/{df}，实际 {got_atk}/{got_def}")
        if slot in (951, 1108, 1110):
            expect(race == 5 and ((v >> 25) & 0xF) == 10 and ((v >> 29) & 7) == 7,
                   f"{game} {name} 种族/等级/属性异常: {v:#x}")

    # --- 14. 两套游戏的主 exe 与全部模式 exe 补丁同步校验 ---
    game_dir = os.path.dirname(exe_path)
    mode_exes = [
        "从零收集(人鱼之泪).exe", "从零收集(私人订制).exe", "从零收集(经典开局).exe",
        "从零收集(迎击之盾).exe", "全卡档(全部卡满三).exe", "我的进度(存档转移).exe",
    ]
    exes = ["joey_pc_cn.exe"] + mode_exes
    for fn in exes:
        expect(os.path.isfile(os.path.join(game_dir, fn)), f"{game} 缺少 {fn}")
    main_data = open(exe_path, "rb").read()
    obk = main_data[0x1F7000:0x1F9000]
    hook_ranges = [
        (P.HELP_HOOK_OFF, 5), (P.MAIN_HOOK_OFF, 5), (P.R_HOOK_OFF, 5),
        (P.PLACE_OFF, 5), (P.AI_BRANCH_HOOK_OFF, 5), (P.POLL_HOOK_OFF, 6),
        (ENQ_VA - 0x400000, 5), (P.BLOCK_OLD_VA - 0x400000, 5),
        (P.MASK_FILTER_HOOK_OFF, 8), (0x16DE78, 11),
        (0x5D9C08 - 0x400000, 5),
    ]
    for fn in exes:
        d = open(os.path.join(game_dir, fn), "rb").read()
        expect(len(d) == len(main_data), f"{game} {fn} 大小与主exe不一致")
        expect(d[0x1F7000:0x1F9000] == obk, f"{game} {fn} 的 .obk 未同步")
        for off, n in hook_ranges:
            expect(d[off:off + n] == main_data[off:off + n],
                   f"{game} {fn} 钩子 {off:#x} 未同步")

    print(f"[PASS] {tag}: 巨神兵复活/询问/CPU效果 / 天空龙手牌攻击 / 翼神龙祭品 / 免疫 / 卡数据 / 14个exe同步")


def main():
    for game in GAMES:
        exe = os.path.join(ROOT, game, "joey_pc_cn.exe")
        run_tests(exe)
        run_obelisk_and_other_cards_tests(exe)
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
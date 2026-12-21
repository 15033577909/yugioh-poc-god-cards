"""解析 slifer_runtime.log（32 字节定长二进制记录），输出便于排查的可读文本。"""
import os, struct, sys
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(ROOT, "slifer_runtime.log")
ACT_NAMES = {0x70: "通常召唤/放置(112)", 0x79: "爆炸破坏(121)", 0x66: "效果拉怪(102)",
             0x57: "祭品释放(87)", 0xCE: "效果上场(206)", 0x35: "攻击(53)", 0x71: "动作113", 0xA5: "动作165"}

def main():
    if not os.path.exists(LOG):
        print("还没有日志文件:", LOG); return
    data = open(LOG, "rb").read()
    print("日志大小", len(data), "字节，记录数", len(data)//32)
    t0 = None; cnt = Counter(); acts = Counter()
    for i in range(0, len(data) - 31, 32):
        rec = struct.unpack_from("<8I", data, i)
        if rec[0] != 0x31464C53:
            continue
        _, typ, tick, v1, v2, v3, v4, _pad = rec
        if t0 is None: t0 = tick
        dt = (tick - t0) & 0xffffffff
        cnt[typ] += 1
        if typ == 1:
            act = v1 & 0x7fff; pl = (v1 >> 15) & 1; acts[act] += 1
            print(f"{dt:8d}ms 动作入队 action={act}({hex(act)}) {ACT_NAMES.get(act,'')} "
                  f"arg1={hex(v1)} arg2={hex(v2)} arg3={hex(v3)} arg4={hex(v4)}")
        elif typ == 2:
            pl = (v4 >> 8) & 0xff; zone = v4 & 0xff
            print(f"{dt:8d}ms 召雷弹破坏 player={pl} zone={zone} 卡槽={v1} 攻={v2} 守={v3}")
        elif typ == 3:
            slotv = v3
            slot = slotv & 0xfff; serial = (slotv >> 12) & 0xffff
            pos = "攻" if (slotv & 0x10000000) else ("守" if (slotv & 0x20000000) else "?")
            pl = (v4 >> 8) & 0xff; zone = v4 & 0xff
            print(f"{dt:8d}ms 召雷弹命中 player={pl} zone={zone} 卡槽={slot} 序列={serial} 表示={pos} 已处理={bool(slotv & 0x40000000)}")
        elif typ == 4:
            print(f"{dt:8d}ms AI选怪返回 idx={v1 if v1 < 0x80000000 else v1 - 0x100000000} arg1={v2} arg2={v3} arg4={v4}")
        elif typ == 5:
            print(f"{dt:8d}ms 魔陷取对象免疫拦截 候选(player={v1 & 0xff}, zone={(v1 >> 8) & 0xff})")
        elif typ == 6:
            pl = (v1 >> 15) & 1
            print(f"{dt:8d}ms 动作111(0x6F)目标对象为空已安全跳过(防崩溃) player={pl} "
                  f"arg1={v1&0xffff:#x} arg2={v2&0xffff:#x} arg3={v3&0xffff:#x} arg4={v4&0xffff:#x}")
        elif typ == 9:
            print(f"{dt:8d}ms 补丁启动标记：exe已加载天空龙补丁并成功写入日志")
        elif typ == 10:
            owner = v1 & 0xff; obzone = (v1 >> 8) & 0xff
            z1 = v2 & 0xff; z2 = (v2 >> 8) & 0xff
            print(f"{dt:8d}ms 巨神兵·灵魂能量MAX发动 player={owner} 巨神兵zone={obzone} "
                  f"解放zone={z1},{z2} 破坏对方怪兽数={v3}")
        else:
            print(f"{dt:8d}ms 事件{typ}: {v1:x} {v2:x} {v3:x} {v4:x}")
    print("事件统计:", dict(cnt))
    print("动作入队统计:", {f"{k}({hex(k)})": v for k, v in sorted(acts.items())})

if __name__ == "__main__":
    main()
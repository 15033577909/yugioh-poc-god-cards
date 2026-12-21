import os, glob
ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary"
GAMES = ["Joey the Passion", "Yugi the Destiny"]
EPI = 0x16F27F
CAVE2 = 0x1D9A75
LEN = 139
for g in GAMES:
    for p in sorted(glob.glob(os.path.join(ROOT, g, "*.exe"))):
        d = bytearray(open(p, 'rb').read())
        if len(d) < CAVE2 + LEN: continue
        if d[EPI] == 0xE9 and d[EPI + 1] == 0xF1 and d[EPI + 2] == 0xA7:
            d[EPI:EPI + 8] = bytes.fromhex("5f5e5d5b83c430c3")
            d[CAVE2:CAVE2 + LEN] = b'\x00' * LEN
            try:
                open(p, 'wb').write(d); print(os.path.basename(p), "已撤回召雷弹补丁")
            except PermissionError:
                print(os.path.basename(p), "被占用")
        else:
            print(os.path.basename(p), "无召雷弹补丁")
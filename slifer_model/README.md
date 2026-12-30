# 欧西里斯的天空龙 · 3D 模型（路线 2：官方游戏模型改造版）

> 本目录现行主版本是 **路线 2**：用《游戏王：决斗链接》官方的天空龙 3D 资产（123 根骨骼 + 官方贴图）导入 Blender 后重建材质、删重复翼膜、摆姿、调比例，导出 `.blend` / `.glb` 并渲染成品图。
> 旧的 v4 纯脚本程序化低模（`build_slifer.py`、`slifer_sky_dragon.*`、`renders/slifer_*.png`）已被用户否决，仅作留档，**不要当作现行版本**。
> 与万代 S.H.MonsterArts 手办相比：这是官方动画造型的游戏资产（17,850 面、512 贴图），体型比例/肩刃/角冠细节没有手办雕塑那么粗壮华丽，**不是手办 1:1 复刻**。

## 来源

- The Models Resource：`https://models.spriters-resource.com/pc_computer/yugiohduellinks/asset/307102/`
- 压缩包：`sources/duel_links/slifer_duel_links.zip`，解压目录 `sources/duel_links/Slifer the Executive Producer/`
- 内含 `MMD_004999.dae`（实际导入用 DAE；FBX 版本过旧 Blender 4.5 不认）+ `TEX1/2/3` 的 PNG / NRM / SPEC 贴图
- 官方游戏资产，仅用于个人二创，未确认再分发许可

## 最终模型

- `slifer_dl_model.blend`（约 5.8 MB）：Blender 4.5.18 工程，贴图已打包。`SLIFER_DL_MODEL` 集合内为模型，骨架改名 `Slifer_Rig`；另含灰蓝棚拍场景（`STUDIO_FLOOR/WALL`、`STUDIO_KEY/FILL/TOP/RIM`、`CAM_STUDIO`）
- `slifer_dl_model.glb`（约 2.9 MB）：仅导出 `SLIFER_DL_MODEL` 集合，Y-up，带完整姿态与 PBR 材质。已用 `verify_dl_glb.py` 在干净场景里重新导入验证：31 个 mesh、17,366 面、`Slifer_Rig` 123 根骨骼、9 张贴图全部打包进 GLB，姿态正确
- 模型统计：导入时 33 个 mesh（删掉 2 个完全重叠的翼膜对象）、约 17,850 面、123 骨骼、9 个材质（body01/02/03、face、eye、jewelry、tooth、tongue、claw）
- 改造要点：
  - `_017_rightWing01_obj` 与 `_006_rightWing02_obj`、`_009_leftWing01_obj` 与 `_018_leftWing02_obj` 坐标完全重复（z-fighting），删掉 `_017_*`、`_009_*`
  - 材质重建：Principled + Hue/Sat（S=1.06、V=0.80）+ NormalMap(0.9) + SPEC×0.9 → Specular IOR Level；眼睛自发光 1.2；额宝/宝石低粗糙 + Coat；身体/脸 Coat 0.28
  - 姿态（最终 v6 方案）：整机绕 X -90° 立起，`arm.scale=(1.60, 0.72, 1.60)` 让躯干更粗更短；`head` 均匀缩放 1.34、左右 `UpperArm` 1.22、左右 `Wing` 0.92；上身 S 形后仰、下躯干向画面左斜、长尾大弧线卷圈、双翼水平展开前扣、双臂外展前伸下压张爪、后腿折叠贴尾、张口（`downChin` X 32°、`upperChin` X -10°）
  - 包围盒（blend 内）：min (-3.43, -0.39, 0.06)，max (4.00, 1.62, 4.01)，宽 7.43 × 高 3.95

## 成品渲染（`renders/`）

| 文件 | 说明 |
| --- | --- |
| `dl_final_hero.png` | 1920×1080，128 采样，灰蓝棚拍正面全身主图 |
| `dl_final_close.png` | 1600×1200，112 采样，头胸特写（蓝额宝、黄眼、巨口白牙、双臂） |
| `dl_final_side.png` | 1600×1200，112 采样，左前 3/4 全身（S 形躯干、盘尾、背棘） |
| `dl_final_storm.png` | 1920×1080，128 采样，暗蓝雷暴舞台 + 蓝紫轮廓光（未加闪电曲线，避免白色折线抢镜） |
| `dl_final_preview.png` | 1200×760，24 采样快速预览 |
| `dl_glb_check.png` | GLB 重导入验证用渲染（非交付图） |

## 脚本

| 文件 | 说明 |
| --- | --- |
| `slifer_dl_common.py` | 公用模块：`build_materials()`、`load_slifer()`、`rot_world_rest(arm,bone,rotations)`（rest 空间约定 X=左右、Y=体轴头-Y尾+Y、Z=背/腹）、`set_pose()`、`evaluated_bbox()` |
| `build_dl_slifer.py` | 主构建脚本：导入 DAE → 删重复翼膜 → 重建材质 → 最终姿态 → 棚拍场景 → 保存 blend → 导出 GLB → 渲染 hero。`-- --preview` 出 1200×760 24spp 预览，默认 1920×1080 128spp |
| `render_dl_views.py` | 在已存 blend 上渲染附加视角：`blender.exe -b slifer_dl_model.blend --python render_dl_views.py -- [close|side|storm|all]` |
| `verify_dl_glb.py` | 干净场景重新导入 `slifer_dl_model.glb`，打印对象/骨骼/材质/贴图/包围盒并渲染 `dl_glb_check.png` |

Blender 命令（本机）：`C:\Users\57264\AppData\Local\Programs\Blender\blender-4.5.18-windows-x64\blender.exe`

> 导出 GLB 时必须带 `export_rest_position_armature=False`（Blender 4.5 glTF 导出器默认 True 会导出 rest 姿态，丢掉全部摆姿）。

## 已知差距与下一步

- 与手办差距：官方游戏模型偏细长/动画风，肩刃、角冠不够夸张，贴图 512×512 近看有折面感；要更接近手办雕塑需换 Sketchfab CC-BY 雕塑模型（jovankastrol `e1be89810b0d4bcfb7a7ce84a5353019`，61,591 面，需登录 Sketchfab 下载）或另行细化
- 现已完成 12 秒暗蓝雷暴过场动画（Blender EEVEE 渲染 MP4，见下节）；`Slifer_Rig` 123 根骨骼已做骨骼动画并逐帧烘焙

## 过场动画（`cinematic/`，2026-12-30 完成）

成品：`cinematic/slifer_storm_cinematic_1080p.mp4`（1920×1080、30fps、12.0s、H.264 + AAC 立体声，约 20.6 MB）
海报/剧照：`cinematic/slifer_cinematic_poster.jpg`（标题定格）、`cinematic/slifer_cinematic_roar.jpg`（咆哮特写）

分镜（360 帧 @ 30fps）：
1. f1–78 云中巨影：低机位仰拍，高空盘旋，收翼抱臂、闭口、眼睛暗淡 → 58–72 帧眼睛/额宝点亮
2. f79–170 俯冲降临：整机从高空降下并转正（+5.8 高、+1.9 后、偏航 24°），双翼展开、双臂张开、张口、颈部转正看镜头
3. f171–262 雷神之姿：正面英雄环绕，翼拍/尾波/躯干 S 摆动
4. f263–318 雷霆咆哮：f263–289 推近头胸特写（探头、最大张口、翼上翻、火花爆发 + 冲击波环 + 镜头震动）；f290 切低机位全景（闪电群 + 火花）
5. f319–360 余威定格：拉远，收势；f9.45s 起叠标题「欧西里斯的天空龙 / OSIRIS THE SKY DRAGON」，f11.2s 起渐黑

场景：程序化暴风云世界（Noise + ColorRamp + 地平线辉光 + 闪光混合）、黑色湿镜面地板、6 盏面光（暖主光 + 冷补光 + 蓝/紫轮廓逆光 + 炉火底光）、8 条分叉闪电曲线（按雷电事件闪烁）、9 层雨幕、96+48 颗蓝色/暖色火花、1 个面向镜头的冲击波光环；EEVEE Next 24 采样 + Compositor Bloom + AgX Medium High Contrast。

| 文件 | 说明 |
| --- | --- |
| `cinematic/slifer_cinematic.py` | 主脚本：从 `slifer_dl_model.blend` 搭雷暴舞台 + 逐帧姿态/镜头/灯光/材质/闪电/雨/火花/光环动画并烘焙 → 存 `slifer_cinematic.blend`；`-- --stills 20,90,...` 出预览帧，`-- --bake-only` 只烘焙，`-- --render` 烘焙+渲染 |
| `cinematic/render_cine.py` | 从 `slifer_cinematic.blend` 按帧段渲染（可续渲）：`blender -b slifer_cinematic.blend --python cinematic/render_cine.py -- --out cinematic/frames --scale 100 --samples 24 --start 1 --end 360`（本机约 0.8s/帧，360 帧约 5 分钟） |
| `cinematic/make_cine_audio.py` | numpy 程序化拟音（风暴/低音 drone/pad/雷声/俯冲 whoosh/落地闷响/战鼓/上升音/咆哮 growl+次低频冲击+环状泛音/标题 braam + 卷积混响），输出 `slifer_cinematic_audio.wav` |
| `cinematic/make_title_overlay.py` | Pillow 生成 1920×1080 RGBA 标题叠层 `title_overlay.png`（蓝光晕 + 冰白渐变字 + 字距英文副标 + 两侧细线） |
| `cinematic/pose_probe.py` | 姿态增量探针（验证收翼、抱臂、闭口、抬头、最大张口等增量旋转方向） |
| `slifer_cinematic.blend` | 烘焙好的动画工程（360 帧关键帧：骨架+镜头+灯光+材质+闪电/雨/火花/光环），可直接改帧/改镜头重渲 |

合成命令（重渲帧后；中间帧序列 `cinematic/frames` 已清理，可用 render_cine.py 重新生成）：
`ffmpeg -framerate 30 -i cinematic/frames/f%04d.png -loop 1 -framerate 30 -t 12 -i cinematic/title_overlay.png -i cinematic/slifer_cinematic_audio.wav -filter_complex "[0:v]vignette=angle=PI/7,eq=contrast=1.03:saturation=1.05,fade=t=in:st=0:d=0.5,fade=t=out:st=11.2:d=0.8[bg];[1:v]format=rgba,fade=t=in:st=9.45:d=0.9:alpha=1,fade=t=out:st=11.15:d=0.7:alpha=1[t];[bg][t]overlay=0:0:shortest=1,format=yuv420p[v]" -map "[v]" -map 2:a -c:v libx264 -preset slow -crf 15 -c:a aac -b:a 192k -t 12 cinematic/slifer_storm_cinematic_1080p.mp4`

关键动画约定（写新动画时注意）：
- 在现有 hero pose 之上做增量旋转：`add(bone, [(axis, deg)])` 用 rest 矩阵共轭后 `q_add @ BASE_Q[bone]`；rest 轴 X=左右、Y=体轴、Z=背腹
- 收翼：`leftWing Z+62 Y-18`、`rightWing Z-62 Y+18`（Wing2 ±26、Wing3 ±14，翼爪 Pinky/Index 反向微调）；抱臂：`UpperArm Y±44 X+22`、`ForeArm Y±40 X+45`；闭口：`downChin X-32`、`upperChin X+10`；抬头：颈链与头各 `X-7/-6`；探头：颈链 `X+5.5` + 头 `X+4.5`；最大张口额外 `downChin X+12`、`upperChin X-5`
- 雷电事件表 `THUNDER` 同时驱动：闪电曲线显隐（每事件 +0/+1/+3 帧）、世界闪光与灯光能量、镜头震动；改时间轴时同步改 `cam_state()` 的分镜区间、`THUNDER`、`make_cine_audio.py` 中的 THUNDER
- 渲染 EEVEE 时把 `shadow_pool_size='1024'`，只保留 KEY/RIML 投影，否则 6 盏灯一起投影会报 Shadow buffer full

## 三幻神过场动画 ②：欧贝利斯克的巨神兵（`cinematic/obelisk/`，2026-12-30 完成）

- 模型：官方《决斗链接》Obelisk（`sources/duel_links/obelisk/Obelisk The Tormentor/MMD_004998.dae`，143 骨骼）→ `build_dl_obelisk.py` → `obelisk_dl_model.blend`（DAE 需 +90° X 旋转朝 -Y，深蓝 HSV 调色 Sat 1.16 / Val 0.85 / Coat 0.22，英雄姿态双臂下压、张爪、下颌张开）
- 成品：`cinematic/obelisk/obelisk_cinematic_1080p.mp4`（1920×1080、30fps、12.0s、H.264 + AAC，约 13.4 MB）；海报/剧照 `obelisk_cinematic_poster.jpg`、`obelisk_cinematic_roar.jpg`；烘焙工程 `obelisk_cinematic.blend`
- 舞台：深靛雷暴天空 + Voronoi 裂纹湿玄武岩镜面地板 + 10 根石柱 + 9 条分叉蓝白闪电（THUNDER 事件表驱动）+ 38 颗爆发期漂浮碎石 + 蓝白火星 + 垂直/地面/水平光环 + 6 盏灯；AgX Medium High Contrast + Bloom
- 分镜（360 帧）：f1–78 低机位仰拍剪影下降 → f79–170 降落+展翼+f166(5.53s) 落地震屏 → f171–262 英雄环绕 → f263–290 仰拍举臂“灵魂能量 MAX”爆发特写 → f291–318 低机位全景爆发 → f319–360 拉远定格；f9.45s 起标题「欧贝利斯克的巨神兵 / OBELISK THE TORMENTOR」冰蓝渐变字
- 脚本：`cinematic/obelisk_cinematic.py`（`-- --stills a,b --scale 0.5 --samples 8` / `-- --bake-only` / `-- --render`）、`cinematic/make_obelisk_title.py`、`cinematic/make_obelisk_audio.py`（雷暴/落地重击/战鼓/riser/灵魂爆发/标题 braam）

## 三幻神过场动画 ③：太阳神的翼神龙（`cinematic/ra/`，2026-12-30 完成）

- 模型：官方《决斗链接》Ra（`sources/duel_links/ra/Mega Ultra Chicken/MMD_005000.dae`，138 骨骼）→ `build_dl_ra.py` → `ra_dl_model.blend`（出厂即 Z 朝上朝 -Y；源贴图极暗，HSV Sat 1.20 + Gamma 0.44 + 暖金 tint 提亮成古金；英雄姿态为悬浮+展翼+双臂外展+长尾 S 形前甩，尾 22 节逐节旋转叠加正弦波）
- 成品：`cinematic/ra/ra_cinematic_1080p.mp4`（1920×1080、30fps、12.0s、H.264 + AAC，约 13.0 MB）；海报/剧照 `ra_cinematic_poster.jpg`、`ra_cinematic_roar.jpg`；烘焙工程 `ra_cinematic.blend`
- 舞台：黄昏沙漠天空 + 双球金焰太阳（`CINE_SUN_CORE` 球面用世界坐标 XZ 平面半径做径向渐变：白金心 → 橙红边，外圈由 Bloom 生成光晕，旧的平面 Halo 球已 `hide_render`）+ 暗镜面尼罗河水面 + 6 根方尖碑 + 3 座金字塔剪影 + 88 颗上升金色余烬 + 120+56 颗爆发火星 + 金橙光环 + 6 盏暖光
- 分镜（360 帧）：f1–78 仰拍太阳+剪影下降 → f79–170 展翼降临，f166(5.5s) 日耀光环到达 → f171–262 英雄悬浮环绕 → f263–290 3/4 侧面推近咆哮特写 + f272(9.03s) 金色爆发 → f291–318 低机位全景 → f319–360 拉远定格；f9.45s 起标题「太阳神的翼神龙 / THE WINGED DRAGON OF RA」金色渐变字
- 脚本：`cinematic/ra_cinematic.py`、`cinematic/make_ra_title.py`、`cinematic/make_ra_audio.py`（沙漠风/暖色 D 大调合唱 pad/日耀 shimmer/翼拍下降/5.5s 日耀到达+风铃/战鼓/riser/9.03s 金焰爆发+合成龙吼/9.5s 标题 braam）
- 踩坑：Ra 球体径向渐变若用 Object/TexCoord 坐标，先乘 `(1,0,1)` 降到平面半径后再算 LENGTH/MapRange；且之前被半径 8.2 的平面 Halo 球挡住，看起来永远是纯橙圆盘——Halo 用 Bloom 替代后渐变才真正可见。全量渲染用 `blender -b ra_dl_model.blend --python cinematic/ra_cinematic.py -- --render --samples 24`（`--render` 会先保存 `ra_cinematic.blend`）
- 两支成片的 ffmpeg 合成命令与本 README Slifer 节完全一致（换对应目录/文件名即可），帧序列渲染后已清理
# 电弧特效 —— Houdini → UE 接线与调参表

**状态：跑通。** 按住开火键，步枪护木到枪口之间出现 Houdini 里那版电弧；
松手立刻消失；每次按下都从 160 帧里随机挑一帧开始，按住不放就 160 帧循环。

验证过的是 `Lvl_FirstPerson`（它就是 `BP_FirstPersonShooterGameMode` 那张图），
玩家手里的武器是 `BP_ShooterWeapon_Rifle`，第一人称模型 `SKM_Rifle`。
截图在 `Tools/lightning/shots/`。

---

## 1. 数据是怎么过来的（为什么不是 Alembic）

这台 Houdini 是 **Apprentice**，Alembic ROP 直接拒绝执行：

```
Error: Alembic export is only supported in Houdini Core and Houdini FX versions.
```

FBX 也扛不了「每帧拓扑都不一样」的网格（点数和连线每帧都在变，没有可以插值的顶点）。
所以改成自己写一个紧凑的帧序列文件，UE 侧按帧建网格。

| 步骤 | 文件 |
|---|---|
| 从 `Houdini_flash.hip` 的 `/obj/UE_Lightning/OUT_Lightning` 逐帧烘焙 | `Tools/lightning/export_lgtn.py` |
| 产物（21.2 MB，160 帧，642 690 顶点） | `Content/Lightning/UE_Lightning_160.lgtn` |
| UE 侧播放组件 | `Source/.../Weapons/LightningArcComponent.h/.cpp` |

**测出来的量**：160 帧、742 122 顶点、1 375 824 三角、24 fps、6.67 s 一轮，
单帧 4000–5670 点（f80 = 5292 点 / 9780 三角，和 Houdini 里一致）。
几何 z 覆盖 -0.220 … 0.388（整条枪 0.61 m）。

### 坐标

Houdini 里的枪是镜像版的 UE 网格（glTF 进来时翻了手性），所以对照包围盒实测：

```
Houdini 原始   X [-3.197,  2.690]  Y [-26.963, 50.834]  Z [-10.834, 17.596]  (cm)
UE SKM_Rifle   X [-3.197,  2.690]  Y [-26.963, 50.834]  Z [-10.834, 17.596]
```

轴序是 `H_X→UE_X, H_Y→UE_Z, H_Z→UE_Y`。直接照抄是一个反射（det −1，三角绕序会翻），
所以 X 取负换成正规旋转，代价只是电弧绕枪身中面镜像一下——枪本身左右对称，看不出来。

烘焙后的顶点**已经是 `SKM_Rifle` 网格自己的空间（cm）**，所以组件挂在 Muzzle socket 上、
再用该 socket 自己变换的逆把它拉回网格空间，两下正好抵消，同时跟着武器后坐动画一起动。
实测：

```
socket 'Muzzle' in mesh space: loc X=0.000 Y=50.923 Z=9.885  scale 1,1,1
component rel:                 loc X=-50.923 Y=0 Z=-9.885   scale 1,1,1
```

枪口 Y=50.9 与 Houdini 里烘焙出来的 50.8 对得上，位置是逐毫米对的。

---

## 2. 开火接线

| 位置 | 改动 |
|---|---|
| `ShooterWeapon.h/.cpp` | 新增 `MuzzleLightning` 组件；`PostInitializeComponents` 里把不匹配的枪（手枪）摘掉；`BeginPlay` 里贴到 Muzzle socket |
| `StartFiring()` | 加 `StartMuzzleLightning()` |
| `StopFiring()` | 加 `StopMuzzleLightning()` |
| `Build.cs` | 无新增（`ProceduralMeshComponent` 本来就在） |

`AShooterCharacter` 里 `IA_Shoot` 绑的是 `ETriggerEvent::Started` / `Completed`，
所以**一次按下只调一次 `StartSequence`**，按住期间的连发（`RefireRate` 0.1 s）不会重启特效。

### 实测证据（`Saved/Logs/UE_ArtEffect_Burn.log`）

```
[Lightning] 160 frames, 642690 vertices, 1206852 triangles, 24.0 fps (6.67s), 21.2 MB
[Lightning] socket 'Muzzle' in mesh space: loc X=0.000 Y=50.923 Z=9.885 ...
[Lightning] discharge starts on frame 131 of 160 (t = 5.47s of 6.67s, 24 frames/s)
[Lightning] discharge starts on frame 53 of 160 (t = 2.23s of 6.67s, 24 frames/s)
[Lightning] discharge starts on frame 61 of 160 (t = 2.58s of 6.67s, 24 frames/s)
[Lightning] sequence wrapped, one pass takes 6.67s (24 frames/s)
```

按下落在第 36 / 155 / 36 / 43 / 49 / 141 … 帧 —— 起始帧确实随机；
长按期间 `sequence wrapped` 反复出现 —— 按住确实在循环同一组 160 帧。

---

## 3. 可调参数

### 组件 `ULightningArcComponent`（挂在武器蓝图上，不用改代码）

| 参数 | 现值 | 作用 |
|---|---|---|
| `PlaybackScale` | **1.0** | 相对 24 fps 的播放倍率。闪电本身的快慢已经在 Houdini 里做进 160 帧（出生频率是初版的 10 倍），所以 UE 侧保持 1.0，不要再加速；范围 0.05–20 |
| `bRandomStart` | true | 关掉就是每次从第 0 帧开始 |
| `ArcMaterial` | `M_LightningArc` | 电弧材质 |
| `bBuildCollision` | false | 电弧要不要碰撞 |

### 武器 `AShooterWeapon`（Category `Lightning`）

| 参数 | 现值 | 作用 |
|---|---|---|
| `bUseMuzzleLightning` | true | 总开关 |
| `LightningOwnerMesh` | `SKM_Rifle` | 只有用这个网格的枪才有电弧 |
| `LightningAdjust` | 单位矩阵 | 烘焙空间之外再微调用的，正常不用动 |

### Houdini 侧贴合/稠密度（`retune_shape.py` → `conform_shell` 节点）

贴合是靠 `conform_shell` 把每个点夹进一条围绕枪身的环形带（不是夹「离枪口多远」）：

| 参数 | 现值 | 作用 |
|---|---|---|
| `shell_lift` | 0.005 m | 离枪身表面**最小**距离（带的下界） |
| `shell_ceiling` | 0.040 m | 离表面**最大**距离（带的上界）—— 想让闪电更张开就抬这个 |
| `floor_gap` | 0.0002 m | 下界的兜底，别动 |
| `muzzle_z` | 0.387 m | 任何点都不许越过枪口 |

> 踩过的坑：`shell_ceiling` 早期只作用在生成阶段的半径上，而 `conform_shell` 的上界
> 写的是 `shell_lift`，所以 20 mm → 40 mm 看起来几乎没变（真正的带宽一直是 22 mm）。
> 现在带宽 = `[shell_lift, shell_ceiling]`，两个参数各管一头。

稠密度由两个数决定，别只看其中一个：

```
同屏条数 = 击打数 strikes × 每次副本 trunk_sides × 存活 hold
变化频率 = 击打数 strikes / 160
```

初版（被认可的形状）是 `20 × 2 × 0.115` = **4.6 条**同屏、**0.125 次/帧**出生；
现在 `200 × 1 × 0.020` = **4.0 条**同屏、**1.25 次/帧**出生 —— 同屏量一样，变化频率 10 倍。

但真正决定"糊不糊"的是**每帧闪电的总长度**，因为闪电拉长之后同屏条数不变也会变糊：

```
被认可那版   4.6 条 × 0.284 m = 1.3 m
上一版       9.6 条 × 0.61  m = 5.9 m   ← 实测 89 m 的线长，糊成团
现在         4.0 条 × 0.61  m = 2.4 m   ← 实测 36 m 的线长
```

（实测值比估算高，是因为每条闪电由 5 段 + 分叉 + 辉光 pass 组成，但比例一致。）

### Houdini 侧长度 / 碎屑（同样在 `retune_shape.py`）

| 参数 | 现值 | 作用 |
|---|---|---|
| `Z_ROOT` | **-0.180** | 电弧根部所在的 z。根部实际散布在 `Z_ROOT-0.04 … Z_ROOT+0.06`（即 -0.22 … -0.12），覆盖到枪身/枪托 |
| `zMuz` 散布 | **0.120 m** | 每条闪电的**前端**在 `Z_TIP-0.12 … Z_TIP` 之间随机。原来是 0.040，导致 400 条闪电的前端全挤在枪口 4 cm 内，第一人称只看得到枪口一团白球，其余部分又细又暗 |
| `root_width` | **0.0013** | 主闪电根部粗细（被认可那版 0.0040；后来减半到 0.0012，实测在 30 cm 外只有 0.7 像素、中后段整段看不见，回调到 0.0013） |
| 枪口分叉削减 | `z > 0.08` 起线性加权到 `z = 0.18`，前端分叉 **100%** 跳过 | 前二分之一的分叉全部去掉，**枪身（z<0.08）完全不生效** |
| `zMuz` 散布 | **0.300 m** | 每条闪电前端落在 `Z_TIP-0.30 … Z_TIP`。散布越大，穿过前二分之一的闪电越少（实测 z>0.25 的点从 512 → 72~426，看帧） |
| `spark_seed.z_end` | **0.150** | 细碎层只铺到枪身前半段起点，枪口没有碎屑 |
| `trunk_sides` | **2** | 每次击打几条（一对跨在枪顶两侧）。同屏条数 = `strikes × sides × hold` = `18×2×0.115 ≈ 4.1 条` |
| `hold` | **0.115** | 一条闪电的存活时间（loop 比例），0.115×160 = 18.4 帧。**0.020 那版只有 3.2 帧，等于频闪，是"糊成一团乱麻"的主因** |
| 每帧闪电总长 | **实测 21.2 m** | 这才是"糊不糊"的度量：早两版分别是 89.0 m（糊成团）和 16 m（被认可那版） |
| `trunk_runs` | **24** | 转角间距仍约 27 mm（10 → 16 → 24 跟着长度变） |
| `trunk_chunk_duty` | 0.85 | 一条闪电切 5 段，每段点亮的时间比例 |
| `tip_width` | **0.80** | `u=1` 是**枪身端**，即远端粗细。0.55 时中后段几乎不可见（用户说"绿框空"） |
| `shell_lift` / `shell_ceiling` | **0.0025 / 0.026** | 贴合的上下界 |
| `cap_shell()` | **min(58 mm, 1.55×该 z 最宽半径)** | 把 shell 表按 z 站段压回一个"枪能解释"的圆柱：弹匣格里的 207 mm 会被压到 58 mm，枪管前段压到 23 mm |
| 方位窗口 `azCam/azSpan` | **π/2 ± 60°** | 见下节"眼睛窗口"。这是**左侧竖直乱辫**的解药 |
| 相对上界 | `min(CEIL, 0.22·base + 0.003)` | 枪管细的地方（base≈15 mm）只允许 6 mm，护木 9 mm，机匣 14 mm。固定上界会让细枪管处的闪电看着"飘在枪旁边"——用户就是这么指出来的 |
| 弹匣避让 | z<0.10 时避开 -Y 方向 ±1.0 rad | 表面壳表在朝弹匣的方位读数是 150–200 mm，闪电会顺着弹匣铺开；弹匣在第一人称里在枪身背面/下面，全被挡住（实测 r 最大值从 168 mm 降到 90 mm） |
| `spark_count` / `spark_seed.z_start` | **147 / -0.220** | 细碎小闪电：数量 ×2/3，跟着主闪电铺到枪身 |

> 还有一个必须记住的坑：`R2` 表原来只从 z = 0 开始（`bz<0` 直接 return），
> 枪身的后半段（负 z）根本没有采样。现在整个表用 `ZSH = 0.150` 偏移，
> 索引统一写成 `(z + ZSH) / BINW`，`NB` 46 → 62 保证右端仍到 0.47。
> 另外主闪电的 `zcl` 原本**既当索引又当坐标**，直接加偏移会把点本身推前 15 cm
> （还被 `muzzle_z` 夹住，于是所有点在枪口堆成一坨）。现在索引叫 `zidx`，坐标仍是 `zc`。

---

### 眼睛窗口（左侧竖直乱辫的解药）

腰射版最重要的一条：**电弧的方位角只铺在玩家眼睛能看见的那半边**，不再绕枪一圈。

* UE 第一人称相机在枪管轴线的**上方偏后**，所以玩家能看到的是枪的顶面和两个上侧面。
* 旧版用黄金角在 360° 上均分，于是三分之二的电弧落在**背面**。一根 40 cm 长、贴着金属的电弧，在近乎侧看的角度下不会读成闪电——它会**投影成一条竖直的柱子**，叠在一起就是挂在护木左侧的那团乱辫，同时也解释了枪口为什么总堆在一起（浪费掉的背面几何在轮廓线处自我重叠）。
* 现在：`azCam = π/2`（正上方），`azSpan = 2.10 rad`（约 120°），窗口内用黄金比例布点所以 160 帧不重复；一次击打的两条分别落在窗口的前后半，跨在枪顶两侧，而不是相差半圈。
* 顺带把 `upw`（"枪口上方不许有电弧"）整条关掉：它会把每根电弧的**根部**从顶上推开，而顶面正是唯一看得见的地方，等于反向操作。

实测：同一批参数下，左外侧的悬空乱辫从"一整列"降到"没有"，电弧落到导轨上。

**当前采用值**：`azCam = 2.10`、`azSpan = 1.70`，并且**每个转角都夹回窗口**
（`az = 2.10 + clamp(az - 2.10, -0.85, 0.85)`）。之前只夹了根部 `az0`，之后
的随机走位每步最多 ±0.66 rad、走 10 步，会把窗口走穿——这就是为什么
`azCam` 试了 1.00 / 1.57 / 2.10 / 2.60 / 3.14 五档，画面看起来都差不多。

### 一个已经被排除的假设：白色护木下方不是枪

用户一直指"黑导轨和手之间那块白色护木"应该铺满电弧。实测排除了三种解释：

| 假设 | 实测 | 结论 |
|---|---|---|
| 电弧被薄壳包在护木里面 | 把中段最小离面距离从 1.5 mm 抬到 20 mm，电弧变成大而飘的远线，那块面依然空 | **排除** |
| 方位角没瞄准那块面 | 扫了 1.00 / 1.57 / 2.10 / 2.60 / 3.14 | **排除**，五档都一样 |
| 电弧分布不均 | 恢复 360° 全圈 + 40 次击打 | **排除**，整枝枪四周都有电弧，那块面依然空 |

剩下唯一解释：**那块白色面不在 `UE_AR_Rifle` 上**。旁证有两个：

* 枪的包围盒 x 只有 **±2.94 cm**（宽 5.9 cm），而画面里那块面约 11 cm 宽；
* 把 `UE_AR_Rifle` 单独从实测眼睛位置渲染出来（`render_look.py` 的 `hip` 机位），
  枪身是一条细长带子，没有那块宽面。

所以它是第一人称**手臂/袖子**。Houdini 里围着步枪烘的电弧永远铺不到它上面；
要覆盖它必须另做一层绑在手部骨骼上的电弧（需要对角色网格烘焙，不是步枪）。


### 材质 `M_LightningArc`（`/Game/Effect/Lightning/`）

Additive + Unlit + 双面，`Constant3Vector × ScalarParameter("Intensity")` → Emissive。

当前 `Intensity = 2.2`，颜色 `(0.08, 0.32, 1.0)`。

改色/改亮**不用重编译**，跑一次：

```
UnrealEditor-Cmd.exe <project>.uproject -run=pythonscript -script=Tools\lightning\tune_material.py
```

改 `Tools/lightning/tune_material.py` 顶上那两个常量即可。

---

## 4. 重新烘焙

改了 Houdini 里的闪电之后：

```
hython Tools\lightning\export_lgtn.py
```

会重写 `Content/Lightning/UE_Lightning_160.lgtn`。帧数、点位、三角数变了都不用改 C++，
文件头里带着帧表和 fps，`LoadSharedSequence()` 全部按表读。

文件格式（小端）写在 `export_lgtn.py` 的 docstring 里。

---

## 5. 已知的、你可能想动的

* **电弧现在是亮蓝白**，和 Houdini 里那一版的白描边读感接近；要更蓝就压
  `Intensity` 或把颜色往 `(0.05, 0.22, 1.0)` 推。
* **枪口那堆细长的白色射线不是电弧** —— 是之前就有的 `Nia_MuzzleSpark` 尼亚加拉火花，
  一直没动。要只留电弧可以在 `SpawnMuzzleFX` 里关掉。
* **整把枪泛紫** 也是之前就有的激光体积光/落点光源，同样没动。
* 电弧**只对持枪者可见**（`bOnlyOwnerSee`），第三人称看不到。
* 每个用 `SKM_Rifle` 的角色都会建自己的网格段，但**数据只有一份**（静态共享，24.2 MB）。
* 播放是每动画帧建一次 mesh section（24 次/秒），不是每游戏帧；
  `PlaybackScale` 保持 1.0，所以重建频率就是 24 次/秒。
* 文件在 `Content/` 下但不是 uasset，已加进 `DefaultGame.ini` 的
  `DirectoriesToAlwaysStageAsNonUFS`，打包会带上。

## 6. 改了哪些文件

```
新增  Content/Lightning/UE_Lightning_160.lgtn
新增  Content/Effect/Lightning/M_LightningArc.uasset
新增  Source/UE_ArtEffect_Burn/Variant_Shooter/Weapons/LightningArcComponent.h/.cpp
改动  Source/UE_ArtEffect_Burn/Variant_Shooter/Weapons/ShooterWeapon.h/.cpp
改动  Config/DefaultGame.ini          （打包带上闪电文件）
改动  UE_ArtEffect_Burn.uproject      （开 PythonScriptPlugin，工具脚本用）
工具  Tools/lightning/*.py *.ps1      （烘焙、材质、自动开火截图）
```

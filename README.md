# UE_ArtEffect_Burn — UE 5.8 特效演示工程

> 一个 Unreal Engine 5.8 的**第一人称特效试验工程**，主体是三件事：
> **① Houdini 烘焙的枪口电弧**（160 帧、64 万顶点，逐帧建网格）、
> **② Niagara 的枪口火花 / 墙面火花**、
> **③ 一套机械损伤 FX 合集的接入**。
>
> 启动关卡 `Lvl_FirstPerson`，武器 `BP_ShooterWeapon_Rifle`，按住开火键看电弧。

---

## 1. 工程概况

| 项 | 值 |
|---|---|
| 引擎 | **Unreal Engine 5.8**（`EngineAssociation: 5.8`） |
| 模块 | `UE_ArtEffect_Burn`（Runtime），继承 UE 的 Third Person 模板骨架，另含 `Variant_Shooter` / `Variant_Horror` 两套变体 |
| 启动关卡 | `/Game/FirstPerson/Lvl_FirstPerson` |
| 默认 GameMode | `BP_FirstPersonGameMode` |
| 地图 | `Lvl_FirstPerson`、`Variant_Shooter/Lvl_Shooter`、`Variant_Horror/Lvl_Horror`、`MechanicalDamageFX/Maps/Overview` |
| 启用插件 | `PythonScriptPlugin`（工具脚本用）、`StateTree`、`GameplayStateTree`、`ModelingToolsEditorMode`、`ModelContextProtocol` / `MCPClientToolset` / `AllToolsets` / `AIModuleToolset` |
| 渲染 | Substrate 保持工程原值开启 |

---

## 2. 三块内容

### 2.1 枪口电弧（Houdini → UE）

Houdini Apprentice 不支持 Alembic 导出，FBX 又扛不住「每帧拓扑都变」的网格，所以自己定了一个
紧凑的逐帧文件格式 `.lgtn`，UE 侧按帧建 `ProceduralMesh` 段。

| 环节 | 文件 |
|---|---|
| Houdini 逐帧烘焙 | `Tools/lightning/export_lgtn.py`（`hython` 跑） |
| 产物（21.2 MB，160 帧，642 690 顶点） | `Content/Lightning/UE_Lightning_160.lgtn` |
| UE 播放组件 | `Source/UE_ArtEffect_Burn/Variant_Shooter/Weapons/LightningArcComponent.h/.cpp` |
| 接线 | `ShooterWeapon.h/.cpp` 的 `StartFiring()` / `StopFiring()` |
| 材质 | `Content/Effect/Lightning/M_LightningArc`（Additive / Unlit / 双面，`Intensity = 2.2`，颜色 `(0.08, 0.32, 1.0)`） |

关键参数：`PlaybackScale = 1.0`（相对 24 fps）、`bRandomStart = true`（每次按下随机起始帧）、
`bBuildCollision = false`；武器侧 `bUseMuzzleLightning = true`、`LightningOwnerMesh = SKM_Rifle`。

`Content/Lightning/*.lgtn` 不是 uasset，已通过 `DefaultGame.ini` 的
`DirectoriesToAlwaysStageAsNonUFS=(Path="Lightning")` 保证打包时带上。

> 完整的坐标推导、开火接线证据、Houdini 侧 20 多个调参项（`shell_lift`、`shell_ceiling`、
> `Z_ROOT`、`zMuz`、`trunk_sides`、`hold`、眼睛窗口 `azCam/azSpan` …）见
> **[LIGHTNING_UE.md](LIGHTNING_UE.md)**。

### 2.2 枪口 / 墙面火花（Niagara）

| 系统 | 用途 | 材质 |
|---|---|---|
| `Nia_MuzzleSpark` | 开火时枪口蓝紫电火花（湍流 + 碰撞 + 粒子光照）| `M_Sparks` |
| `Nia_WallSpark` | 子弹命中点火花（反弹 + 落地）| `M_Sparks` |

接线在 `ShooterWeapon.cpp`（`MuzzleFXSystem` / `MuzzleFXScale` / `MuzzleFXOffset`）与
`ShooterProjectile.cpp`（`ImpactFXSystem` / `ImpactFXScale`）里，旋转约定
`MakeFromZY(方向或法线, Up)`，即系统内部局部 +Z = 枪管 / 法线。

> 两套系统的逐发射器数值（数量、寿命、尺寸、速度、锥角、HDR 颜色）见
> **[SPARK_STATUS.md](SPARK_STATUS.md)**；为什么「恢复了却完全不一样」见
> **[SPARK_MUZZLE_CHANGES.md](SPARK_MUZZLE_CHANGES.md)** —— 结论是那个参考包的
> `Sprite Size Mode = Random Non-Uniform`，改粗细只能动 `Sprite Size Min/Max`。

### 2.3 机械损伤 FX

`Content/MechanicalDamageFX/` 是一套（第三方）机械/混凝土受击特效合集：8 组 Niagara 系统
（`NS_ImpactDebris_*` / `NS_InternalParts_*` / `NS_RobotImpact_*`）、贴图，以及一张
`Maps/Overview` 预览图。工程里没有把它接到武器上，只是导入备用。

---

## 3. 仓库里有什么 / 没有什么

**入库**：`Source/`、`Config/`、`Content/`（除下面的例外）、`houdini_flash_tools/`（Houdini 侧
Python 与资产）、`Tools/lightning/*.py *.ps1`（烘焙、材质、自动开火截图等工具）、
根目录三份 `*.md` 技术文档、`make_retune_shape.py`。

**不入库（`.gitignore` 里有原因）**：

| 路径 | 大小 | 原因 |
|---|---|---|
| `Content/Characters/Mannequins/` | 125 MB | UE5 Third Person 模板自带的 Manny/Quinn，不是本工程成果 |
| `Tools/lightning/shots/` | 1.45 GB | 1179 张 Houdini 烘焙/调试截图 |
| `flash_some/` | 133 MB | 工程内嵌的另一个 UE 工程，与本项目无关 |
| `Binaries/ Intermediate/ Saved/ DerivedDataCache/ .vs/` | — | 生成物 |

`Content/Characters/Mannequins` 缺失会让 `Lvl_Shooter` / `Lvl_Horror` 里的角色引用变空；
需要的话用同版本引擎新建一个「Third Person」模板工程，把它
`Content/Characters/Mannequins` 整个目录拷回 `Content/Characters/` 即可。

---

## 4. 怎么跑

1. 用 **UE 5.8** 打开 `UE_ArtEffect_Burn.uproject`（首次会提示编译 `UE_ArtEffect_Burn` 模块，选「是」）；
2. 打开 `Content/FirstPerson/Lvl_FirstPerson`；
3. PIE 后**按住开火键**——护木到枪口之间出现电弧，松手立刻消失，长按则 160 帧循环。

改了 Houdini 里的闪电之后重新烘焙：

```
hython Tools\lightning\export_lgtn.py
```

会重写 `Content/Lightning/UE_Lightning_160.lgtn`；帧数 / 点位 / 三角数变了都不用改 C++，
文件头里带帧表和 fps。

改电弧颜色 / 亮度不用重编译：

```
UnrealEditor-Cmd.exe UE_ArtEffect_Burn.uproject -run=pythonscript -script=Tools\lightning\tune_material.py
```

---

## 5. 已知的、你可能想动的

* **枪口那堆细长的白色射线不是电弧** —— 是 `Nia_MuzzleSpark` 的尼亚加拉火花，一直没动；
  要只留电弧可以在 `SpawnMuzzleFX` 里关掉。
* **整把枪泛紫** 是既有的激光体积光 / 落点光源，同样没动。
* 电弧**只对持枪者可见**（`bOnlyOwnerSee`），第三人称看不到。
* 每个用 `SKM_Rifle` 的角色都建自己的网格段，但**数据只有一份**（静态共享）。
* 播放是每动画帧建一次 mesh section（24 次/秒），不是每游戏帧。
* 用户一直指的那块「黑导轨和手之间的白色护木」实测**不在步枪网格上**，是手臂/袖子；
  要覆盖它必须另做一层绑在手部骨骼上的电弧（见 `LIGHTNING_UE.md` 的排除表）。

---

## 6. 许可

本仓库暂无 LICENSE 文件；在作者补充之前，默认保留所有权利。
`Content/MechanicalDamageFX/` 与 `Content/Characters/Mannequins/` 使用的是第三方/引擎自带资产，
其授权按其原始来源。

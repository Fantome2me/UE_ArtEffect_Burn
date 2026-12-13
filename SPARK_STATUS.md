# 枪口火花 / 墙面火花 —— 状态与调参表

**状态：渲染已通。** `Nia_GunSpark` 在开火时出现在枪口，`Nia_WallSpark` 在子弹命中点出现，
蓝紫色调。后续由你判断画面，我按反馈改参数。

## 开火接线（已完成，C++ 已编译）

| 文件 | 内容 |
|---|---|
| `ShooterWeapon.h/.cpp` | `MuzzleFXSystem`、`MuzzleFXScale`、`MuzzleFXOffset`；`Fire()` → `SpawnMuzzleFX()` |
| `ShooterProjectile.h/.cpp` | `ImpactFXSystem`、`ImpactFXScale`；`NotifyHit` 在 `Hit.ImpactPoint` 生成 |
| `Build.cs` | 加了 `"Niagara"` |

默认指向 `Nia_GunSpark` / `Nia_WallSpark`，不改蓝图就能生效；
`StartFiring/StopFiring` 已 `BlueprintCallable`。

旋转约定：`MakeFromZY(射击方向 或 命中法线, UpVector)`，即系统内部 **局部 +Z = 枪管/法线**。

## 可调参数（你说方向，我改数值）

### Nia_GunSpark（枪口）

| 发射器 | 数量 | 寿命(s) | 尺寸 | 速度 | 锥角 | 颜色(蓝紫, HDR) |
|---|---|---|---|---|---|---|
| `GunSparks` | 120 | 0.11 | 7×4 | 2100 | 165° | (1.7, 2.3, 6.5) |
| `GunSparksViolet` | 70 | 0.14 | 8×4.5 | 1600 | 175° | (2.2, 0.7, 4.5) |
| `GunArc` | 9 | 0.20 | 16×7 | 520 | 170° | (1.0, 1.6, 5.0) |
| `GunFlash` | 6 | 0.05 | 11 圆 | 静止 | — | (3.4, 4.4, 9.0) |
| `GunHalo` | 4 | 0.08 | 18 圆 | 静止 | — | (1.2, 1.8, 4.6) |

其它：`GravityForce` 重力、`Drag` 阻力（越大衰减越快，火花越"短促有力"）、
`MuzzleFXScale` / `MuzzleFXOffset`（枪口整体大小 / 前移距离）。

### Nia_WallSpark（墙面）

| 发射器 | 数量 | 寿命(s) | 尺寸 | 速度 | 说明 |
|---|---|---|---|---|---|
| `WallParallel` | 90 | 0.12 | 7×4 | 2100 | 锥角 175°，贴墙面爆散 |
| `WallBounce` | 30 | 0.32 | 8×4.5 | 1500 | 有 `Collision`，撞到东西会反弹 |
| `WallFlash` | 8 | 0.05 | 12 圆 | 静止 | 命中点闪光 |
| `WallDrift` | 12 | 1.1 | 2 圆 | 420 | 慢速飘落/累积 |

## 反馈方式

直接说效果就行，例如：
* 「枪口火花太多太密」→ 降 `GunSparks` 数量 / 缩短寿命
* 「不够猛」→ 提高速度、加大 `Drag`、缩短寿命、加大 `GunFlash`
* 「太蓝了 / 要更紫」→ 改颜色，或调两个发射器的数量比
* 「火花太长 / 太短」→ 尺寸 X、以及 `Drag`
* 「枪口位置偏了」→ 改 `MuzzleFXOffset` / 武器的 `MuzzleSocketName`
* 「墙面火花方向不对」→ 改 `WallParallel` 锥角，或 `WallBounce` 的锥角

## 备注

* `GunSparks` 上有 **两个渲染器**（Mesh + Sprite）。工具的 `RemoveRenderer` 无效，
  Mesh 那个是 `bIsEnabled=false` 关掉的。要彻底删掉可以在 Niagara 编辑器里手动删。
* 之前做过但现在未使用的资产：`SM_SparkCone*`、`M_SparkMesh/C`、`M_SparkSolid*`、
  `M_ArcT/M_GlowT/M_SparkArc/...`、`MI_SparkBlue/Violet`、`MI_DefArc/DefGlow`、
  `Tex/T_TE4_q*`、`Tex/T_TE01_r*`、`Tex/T_TSM_glow`。要清理告诉我。
* `r.Substrate` 保持项目原值 `True`，没有改动。

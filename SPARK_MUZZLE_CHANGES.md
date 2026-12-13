# 枪口 / 墙面火花 —— 为什么"恢复了却完全不一样"，以及现在的状态

## 根因

参考包的 `InitializeParticle` 里 **`Sprite Size Mode = Random Non-Uniform`**（读回确认），
此时真正生效的是 **`Sprite Size Min` / `Sprite Size Max`** 这一对随机上下限，
而 `Sprite Size` 本身回读是 `Unsupported`。

我之前所有的"改尺寸"都是在写**单个 `Sprite Size` 值**（`(10,10)`、或细针 HLSL `float2(...)`），
等于把**逐粒子随机尺寸**整块替换成一个固定值 ——
所以即使把 10×10 写回去，也回不到原来那一版：随机的粗细变化已经没了。
另外上一轮还改过渲染器 `alignment`（改成 `VelocityAligned`），同样没有恢复。

## 这次的做法

不在被污染的资产上修补，而是：

1. 删掉 `Nia_MuzzleSpark` / `Nia_WallSpark`
2. 从**原始包 `NS_Sparks_Medium`**（从未被我改过）重新复制
3. 只施加数值，**完全不碰** `Sprite Size` / `Sprite Size Mode` / `alignment`

## 现在两套系统的数值

| 项目 | 枪口 `Nia_MuzzleSpark` | 墙面 `Nia_WallSpark` |
|---|---|---|
| Color（蓝紫） | (1.9, 2.6, 7.5) | (1.9, 2.6, 7.5) |
| 暖色 `Color` 模块 | 已移除 | 已移除 |
| Lifetime | `lerp(0.09, 0.19)` 随机 | `lerp(0.35, 0.8)` 随机 |
| AddVelocityFromPoint | `lerp(320, 640)` 随机 | `lerp(240, 560)` 随机 |
| AddVelocityInCone | `lerp(260, 520)` / 60° / 0.5 | `lerp(280, 620)` / 115° / 0.45 |
| Sphere Radius | 1.5 | 3.0 |
| Drag | 16 | 3 |
| Gravity | (0,0,-320) | (0,0,-900) |
| Spawn Count | 45 | 40 |
| **Sprite Size / Mode / 对齐** | **出厂原值（未改动）** | **出厂原值（未改动）** |

墙面版本把 `Cone Axis` 设为局部 (0,0,1) = 墙面法线（C++ 用
`MakeRotationFromZY(命中法线, Up)` 生成），火花朝墙外飞；
`Collision` + 重力 −900 + 低阻力让它反弹并落地。

## 光照

重新复制后 `LightRenderer` 回到参考包出厂配置（默认启用），粒子光照仍在，
只是没有之前叠加的 `colorAdd` / `radiusScale` 增强。
需要更亮告诉我，我单独调光照参数（不动粒子外观）。

## 组成

| 系统 | 内容 | 材质 |
|---|---|---|
| `Nia_MuzzleSpark` | 蓝紫电火花（湍流 + 碰撞 + 粒子光照） | `M_Sparks`（参考包成品材质） |
| `Nia_WallSpark` | 同款，撞击用（反弹 + 落地） | `M_Sparks` |
| `Nia_MuzzleGlow` | 已不再被 C++ 引用（蓝光球已去除） | — |

## 教训

这个参考包的尺寸是**随机上下限**，不是单值。
以后调粗细只能动 `Sprite Size Min` / `Sprite Size Max`，
或保持 `Random Non-Uniform` 模式不变，绝不写单个 `Sprite Size`。

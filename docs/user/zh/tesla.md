# 特斯拉车辆集成与使用指南

此分支移除了 Tesla 自动巡航速度滚轮、CAN 红灯停车、自动转向灯、变道灯和 CAN 唤醒设置。

[English](../en/tesla.md) | [한국어](../ko/tesla.md) | [用户文档目录](../README.md)

本文结合英文、韩文 Tesla 指南和当前仓库实现，说明 Tesla 专用功能，以及手机导航、变道等共享功能在 Tesla 上的接入条件。这里的“支持”表示代码存在相应实现和门禁，不代表所有年款、固件、线束都已实车认证，也不是自动驾驶能力承诺。通用设置的全部取值仍以 [English 设置指南](../en/settings.md)和设备上的本地化说明为准。

**自动转向灯特别限制：已有实车反馈确认左右灯能被触发，但只闪三次。当前代码已实现持续请求、完成取消和人工接管处理；这些逻辑能否让目标车辆全程持续闪烁、再可靠熄灭，仍须采集原始 CAN 日志并在封闭场地验收。不能把软件测试通过或状态 `active` 当成实车通过。**

## 目录

- [车型、硬件与适配边界](#supported-vehicles)
- [功能总览](#features)
- [设置与控制模式](#settings)
- [车辆输入、接入与静止转向](#engagement-and-standstill)
- [协同转向与驾驶员接管](#cooperative-steering)
- [手机导航、App 变道与 ATC](#navigation)
- [胎压、盲点、原厂预警与雷达](#vehicle-feedback)
- [唤醒、P 挡与设备电源](#wake-and-park)
- [排查与封闭场地验收](#validation)
- [实现依据与相关文档](#implementation-reference)

<a id="supported-vehicles"></a>
## 车型、硬件与适配边界

当前 `tesla/values.py` 登记的主要车型如下。年份是代码中的车型描述，不是逐车认证名单；部分 2023 年车辆已使用 HW4，应在车机“软件 → 其他车辆信息”中确认 Autopilot 计算机版本，不要仅凭交付年份选线束。

| 车型 | 硬件 | 当前代码登记年份 | 线束类别 |
|---|---|---|---|
| Model 3 | HW3 | 2019–2023 | `tesla_a` |
| Model 3 | HW4 | 2024–2026 | `tesla_b` |
| Model Y | HW3 | 2020–2023 | `tesla_a` |
| Model Y | HW4 | 2024–2025 | `tesla_b` |

线束必须适合具体车型、硬件和车辆 CAN 布局。年份登记不代表所有附加功能都适用，尤其不能据此认定无拨杆车型也支持本文的自动转向灯。

Model X 虽有平台定义，但接口明确设置为 `dashcamOnly`，不属于本文可驾驶控制的支持范围；Model S 也没有相应平台定义。不要通过选择相近车型或打开开关绕过这些限制。

原厂 Autosteer/FSD 与 carrotpilot 不应同时控制转向。在能读到原厂 Autosteer 设置的车辆上，该设置必须关闭；普通 TACC 巡航本身不被当成 Autosteer 冲突。代码针对部分已识别 EPS 固件提供 FSD 14 控制类型兼容，这不等于所有 FSD 14 版本均已适配。出现未知固件、`invalidLkasSetting` 或 `FSD 14 detected, but FW not in FSD_14_FW set` 时，应检查车辆设置和固件匹配，不要关闭冲突检查。

被识别为原厂 Summon/Autopark 会话时，Panda 停止本方控制发送并保留原厂通信。这不是 carrotpilot 实现了召唤或自动泊车，也不能用它与原厂自动驾驶同时操作。

<a id="features"></a>
## 功能总览

| 功能 | 当前行为 | 必要条件或边界 |
|---|---|---|
| 横向控制 | 按规划角度发送转向请求 | 支持车型、有效车辆输入、横向许可、无 EPS/原厂转向冲突 |
| 原厂纵向模式 | 由原厂 ACC/TACC 负责加减速 | 不启用 alpha longitudinal；不启用 DAS 限速自动滚轮 |
| carrotpilot 纵向模式 | 发送加减速和取消请求 | `AlphaLongitudinalEnabled`、可用的开发配置及匹配 Panda 固件 |
| 协同转向 | 在规划转向上叠加驾驶员扭矩意图 | 仅车速严格大于 25 km/h 时使用扭矩叠加；低速仍可正常横向控制 |
| 手机导航与 App 变道 | 使用现有 Carrot 导航、ATC 和变道状态机 | App 通信正常；保留原有使能、盲点和确认规则 |
| 三指触屏 | 切换 `AlwaysLateral` 的 0/1 | 额外 CAN 提供触点数据；松开后下一次接触才再次切换 |
| 四轮胎压 | 读取并提供给共享显示 | 额外 CAN 提供 TPMS 数据 |
| 原厂盲点、FCW/AEB | 读取原厂状态，保留安全层让行规则 | 依赖原厂信号，不是新增碰撞避免能力 |
| DAS 道路信息 | 相关数据服务可提供停止线距离和信号灯颜色 | 只提供新鲜原厂数据，不授予导航或起步权限 |
| 可选前向雷达 | 解析匹配的 Continental 雷达目标 | 特定早期车辆、对应雷达及单独正确接入 |
| 实际静止时转向 | ESP 确认静止时可允许横向控制 | 仍需横向已开启、输入就绪和其他控制许可 |

代码中的 `CANBUS.party = 0`、`vehicle = 1`、`autopilot_party = 2` 是 Panda 逻辑总线编号，不是连接器针脚图。额外车辆 CAN 的检测条件是 CAN1 收到 `0x3DF`。检测成功只建立基础条件，不能替代各功能自己的消息、模板和反馈检查。

<a id="settings"></a>
## 设置与控制模式

| 参数或设置 | 默认/来源 | 作用与限制 |
|---|---|---|
| `AlwaysLateral` | 保留既有值；“全时横向控制” | 三指触屏可实时切换；允许巡航未激活时使用已开启的横向控制，仍受前进挡、输入就绪和故障检查约束 |
| `AlphaLongitudinalEnabled` | 开发设置中的 alpha longitudinal | 决定是否申请 carrotpilot 纵向控制；受平台和构建限制，不等同实验驾驶模式 |
| `ExperimentalMode` | 共享实验模式设置 | Tesla 三指触屏不再修改此参数；实验/Chill 模式由原有设置入口管理 |
| `ExperimentalModeConfirmed` | 用户确认实验模式说明后的状态 | 三指切换 `AlwaysLateral` 不再依赖此状态；实验模式设置入口保留原有确认规则 |

上述六个 Tesla 开关集中在 Carrot Web 的 **驾驶控制 > 特斯拉专用 > 特斯拉功能**。关闭自动滚轮只停用自动滚轮输出和对应 Panda 权限，不影响人工滚轮、普通纵向控制或其他限速功能。协同转向的 Tesla 实现仍无独立用户开关。

原厂纵向与 carrotpilot 纵向是不同配置。开启 alpha longitudinal 后，Tesla 接口申请纵向控制；仅在检测到额外车辆 CAN 且 `TeslaAutoSpeedLimit` 开启时申请自动限速滚轮权限。Panda 只在 `ALLOW_DEBUG` 构建中接受该纵向权限，不能仅凭参数已开启就认定纵向已生效。纵向控制请求的加速度限制为 `-3.48～+2.0 m/s²`，仍受规划、驾驶员输入及安全层约束，不是车辆必然能实现的制动力保证。

**关闭巡航不一定关闭横向控制**，因为 `AlwaysLateral` 可以让横向继续工作。应查看实际横向状态，不能仅凭巡航图标判断是否仍有转向或自动灯请求。

<a id="engagement-and-standstill"></a>
## 车辆输入、接入与静止转向

车辆状态读取车速、四轮轮速、仪表速度、巡航设置速度、方向盘角度/角速度/扭矩、油门、刹车、挡位、车门、安全带、驻车和保持状态等。显示速度和巡航速度会处理 km/h 与 mph 的转换；主机油门检测使用滞回，减少接近零位的抖动，Panda 仍有独立的踏板安全判断。

### 刹车兼容

较早车辆可能提供 `0x39D IBST_status`，部分新 Model Y 不提供。当前实现改用受支持平台共有的 `0x145 ESP_status` 中 `ESP_driverBrakeApply` 判断驾驶员踩刹车，CarState 和 Panda 使用同一信号来源。Panda 在移动车辆中检测踩刹车时清除控制许可。

这解决的是缺少旧消息造成 `IBST_status not valid`、`canValid = false` 的输入兼容问题，不是修改刹车执行策略。若必需消息缺失或无效，应查线束、总线和消息完整性，不能伪造消息或取消校验。

### 接入、退出与静止

ESP 的 `ESP_vehicleStandstillSts` 用于真实静止判断，不再把原厂巡航是否处于保持状态当成唯一依据。支持车辆在驾驶控制有效时，或在前进挡启用 `AlwaysLateral` 且横向已开启时，可以在真实静止状态转向。

首次启动仍须通过输入就绪检查。EPS 故障、横向关闭、接管抑制等仍可阻止转向；“实际静止可转向”也没有取消仍在低速移动时的最低转向速度门槛。静止时允许转向不等于允许车辆自行起步。

EPS 的正常 `IDLE`、`MIN_SPEED` 抑制状态不再一概当成临时故障；永久故障及其他异常仍受处理。代码也没有仅因部分新 Model Y 的 SCCM 角度有效位为零就判定全部车辆传感器失效。

原厂 ACC 连续处于空闲状态时，不再持续取消新的巡航接入；从原厂 ACC 活动/保持状态真正转入取消状态时，仍短暂转发取消事件。实际使用仍遵守该车辆和当前 Carrot 配置的接入操作，不因本项兼容而自动接入。

<a id="cooperative-steering"></a>
## 协同转向与驾驶员接管

车速严格大于 25 km/h 且横向有效时，协同转向把驾驶员施加的方向盘扭矩转换为角度修正，叠加到规划角度，并限制变化速率。接入时有平滑处理，达到角度限制时会回退多余的累计修正，减少持续顶住限幅的情况。

在 25 km/h 及以下，控制器清除协同修正，回到正常的角度控制和限制；这不是关闭低速或静止转向。停用转向时，请求角度跟随 EPS 测量值，而不是继续沿用规划修正。

执行器反馈报告最终限幅后的请求角度，在两次发送之间保持该请求值；它不是实测执行运动，CAN 角度还存在量化。查看日志时应把请求与 EPS 测量值分别比较。

EPS 强人工干预或高角速度安全抑制仍会停止相应转向请求。原厂转向活动时，Panda 会让原厂转向消息通过并阻止本方转向消息，不能将协同转向理解为可以与 Autosteer/FSD 同时开启。

<a id="navigation"></a>
## 手机导航、App 变道与 ATC

Tesla 沿用 carrotpilot 现有的手机导航链路、`carrotMan` 数据和 `DesireHelper` 决策，不要求安装 xpilot 的导航、模型或其他控制状态机。现有 App 通信入口包括 UDP `7706`，但“已连上 App”不等于已获得导航指令或控制许可。

App 左右变道按钮使用 `LANECHANGE` 请求；短命令只发出约 0.2 秒的变道意图，是否开始和完成仍由原变道状态机决定。导航可提供转弯、准备转弯、分流和 ATC 意图，具体行为仍取决于现有设置及状态。

常用变道条件包括 `LaneChangeNeedTorque`、`LaneChangeBsd`、`LaneLineCheck`、`LaneChangeDelay`、`LaneChangeLeverWait` 等。自动灯不会绕过这些规则，也不会把自己点亮的灯误作驾驶员拨杆确认。关于共享流程和取值，见 [English 变道指南](../en/lane-change.md)。

导航可用、正在变道、请求点灯是三个不同状态。只有符合灯光门禁的自动意图才进入 Tesla 灯光执行器；人工打灯、App 请求或导航图标本身都不保证自动灯会被发送，也不保证车辆会变道或转弯。原有红绿灯和起步限制不变。

## 胎压、盲点、原厂预警与雷达

额外车辆 CAN 提供 `VCSEC_TPMSDisplay` 时，四轮胎压可进入共享显示。Tesla 原始压力转换为 psi，传感器不可用值转换为不可用结果，而不是显示成异常高胎压。没有扩展线或 TPMS 消息时，不能承诺能显示四轮数值。

原厂 `DAS_status` 提供左右后方盲点和前碰撞预警，`DAS_control` 提供 AEB 状态。是否阻止变道仍依赖现有 Carrot 盲点设置和状态机；没有告警不等于周围无人或可以安全变道。

原厂 AEB 激活时，纵向安全逻辑会阻止本方纵向/取消消息并保留原厂 AEB 消息的转发；本方不合成 AEB 事件。原厂紧急转向也有独立的转发优先处理。这是避免控制冲突的规则，不是 carrotpilot 新增了 AEB、FCW 或自动避障能力。

相关数据共享服务运行时，还可从 CAN2 的 `DAS_road` 提供停止线距离和原厂信号灯颜色；超过一秒没有更新时不继续提供旧数据。这不等于导航已接管，也不构成红灯停车或绿灯起步许可。自动转向灯不以开启数据共享服务为前提。

前向雷达是可选的，适用范围为部分约 2017 年中至 2021 年初 Model 3、约 2020 年中至 2021 年初 Model Y 使用的 Continental ARS4-B 雷达。上述范围描述的是雷达硬件，并不把未列入支持范围的旧车型变成可控车型。

雷达需按相应方案接入 CAN1，车型具有雷达 DBC 且检测到 `0x410` 后才启用，解析最多 40 个目标及距离、横向位置、相对速度等，并报告雷达不可用、遮挡或故障。无该硬件/接入时 `radarUnavailable` 为真，不能凭开启导航或设置获得原厂雷达目标。车身扩展 CAN 与雷达接线不是同一适配承诺，不要因为逻辑编号相同就自行并线。

额外 CAN 的 `UI_status2.UI_activeTouchPoints` 变化到三指时会产生按键事件，实时切换 `AlwaysLateral` 的 0/1，下一控制周期读取新值。持续接触、空事件帧和重复按下不会重复切换，松开后才能再次切换。保留既有初始化默认值与已保存值。此手势不再修改实验/Chill 模式，也不依赖实验模式确认状态。

关闭 `AlwaysLateral` 只移除“巡航未激活时”的横向许可；主控制仍处于激活状态时，正常转向可以继续。因此这不是紧急接管、巡航取消、纵向控制权或自动灯开关。前进挡、横向已开启、启动输入就绪和故障检查继续生效。当前 Tesla 驱动没有实现完整的原厂按钮映射，跟车距离按键仍标为待实现；控制器的 Tesla HUD 输出也仍有 TODO，不应把数据可读取误认为可向原厂仪表显示全部 Carrot 信息。

<a id="wake-and-park"></a>
## 排查与封闭场地验收

### 先检查数据，再判断执行问题

| 现象 | 优先检查 |
|---|---|
| 新 Model Y 仍报 `IBST_status not valid` | 是否运行了当前兼容代码；`0x145` 和其他必需 CAN 是否有效 |
| 可导航、可变道，但自动灯不亮 | 开关是否重启生效；CAN1 检测、真实拨杆、BODY 模板、UI/前灯反馈、Panda 权限分别检查 |
| 滚轮可用但灯不可用 | 两者输出地址和反馈不同；不能以滚轮成功替代灯控输入检查 |
| 转向灯只闪三次 | 同步检查请求 ID/方向、连续新模板、TX 回显和实灯反馈；未排除协议/车辆差异，不能只归因于 App 脉冲 |
| 灯还在闪但软件已取消/故障 | 软件状态不是物理熄灯证明；驾驶员处理车辆灯光，保存取消与灯光反馈证据 |
| 自动设置速度停止 | 检查人工暂停、导航优先、限速新鲜度、模板和车辆响应；不一定是故障 |
| 静止不转向 | ESP 静止、首次输入就绪、实际横向状态、挡位、EPS 和原厂冲突条件 |
| 三指触屏无反应 | 额外 CAN 触点数据、是否已松开、`AlwaysLateral` 实际值及横向许可；不要把它当作安全接管按钮 |
| P 挡后驾驶屏未退出 | 先看安全带和车门，可能是保持此前 ignition 的预期行为 |

诊断应同步保留车辆车型、硬件/固件、软件版本、CarParams 功能标志、设置和原始 CAN 时间戳。灯控重点关联 `modelV2.meta.autoTurnSignalDirection/autoTurnSignalRequestId`、真实拨杆有效性/方向/按下计数、`autoTurnSignalStatus`、CAN1 模板与前灯反馈、CAN0 UI 反馈及 Panda 返回结果。日志对外分享前应去除个人和位置等敏感信息。

## 实现依据与相关文档

下列链接指向本仓库实际实现，便于后续核对功能条件。本文是中文补充指南，不替代原有英文、韩文成对维护规则；更新 Tesla 功能说明时也应同步核对这里的支持范围和限制。

| 主题 | 实现或说明 |
|---|---|
| 平台、硬件描述、标志和角度/加速度限制 | [`values.py`](../../../opendbc_repo/opendbc/car/tesla/values.py) |
| 车型、额外 CAN、纵向/灯光/雷达能力判定 | [`interface.py`](../../../opendbc_repo/opendbc/car/tesla/interface.py) |
| 踏板、静止、拨杆来源、胎压、触屏和原厂状态 | [`carstate.py`](../../../opendbc_repo/opendbc/car/tesla/carstate.py) |
| 控制器、协同转向和 DAS 自动滚轮 | [`carcontroller.py`](../../../opendbc_repo/opendbc/car/tesla/carcontroller.py)、[`coop_steering.py`](../../../opendbc_repo/opendbc/car/tesla/coop_steering.py)、[`speed_limit_controller.py`](../../../opendbc_repo/opendbc/car/tesla/speed_limit_controller.py) |
| CAN 封装、FSD 14 类型兼容和前向雷达 | [`teslacan.py`](../../../opendbc_repo/opendbc/car/tesla/teslacan.py)、[`radar_interface.py`](../../../opendbc_repo/opendbc/car/tesla/radar_interface.py) |
| 三指全时横向切换、静止横向和实际状态 | [`car_specific.py`](../../../openpilot/selfdrive/car/car_specific.py)、[`controlsd.py`](../../../openpilot/selfdrive/controls/controlsd.py)、[`card.py`](../../../openpilot/selfdrive/car/card.py) |
| 手机链路、变道/转弯与独立灯光意图 | [`carrot_man.py`](../../../openpilot/selfdrive/carrot/carrot_man.py)、[`desire_helper.py`](../../../openpilot/selfdrive/controls/lib/desire_helper.py) |
| 原厂 DAS 道路信息的新鲜度处理 | [`xiaoge_data.py`](../../../openpilot/selfdrive/carrot/xiaoge_data.py) |
| 自动灯执行、人工交接、取消和故障 | [`tesla_turn_signals.py`](../../../openpilot/selfdrive/car/tesla_turn_signals.py) |
| Panda 转向/纵向、原厂优先及灯光独立门禁 | [`safety_tesla.h`](../../../opendbc_repo/opendbc/safety/safety/safety_tesla.h)、[`safety_tesla_turn_signals.h`](../../../opendbc_repo/opendbc/safety/safety/safety_tesla_turn_signals.h) |
| 默认参数和本地化设置说明 | [`params_keys.h`](../../../openpilot/common/params_keys.h)、[`carrot_settings.json`](../../../openpilot/selfdrive/carrot_settings.json) |
| 唤醒固件选择和电源/挡位逻辑 | [`pandad.py`](../../../openpilot/selfdrive/pandad/pandad.py)、[`can_common.h`](../../../panda/board/drivers/can_common.h) |
| 自动灯移植、测试范围与实车限制 | [移植与测试报告](../../tesla_auto_turn_signals_migration_20261023.md) |
| 共享功能补充 | [English 变道](../en/lane-change.md)、[速度与减速](../en/speed-deceleration.md)、[巡航与跟车距离](../en/cruise-gap.md)、[雷达](../en/radar.md)、[Carrot Web](../en/carrot-web.md) |

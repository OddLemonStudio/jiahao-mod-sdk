# 嘉豪 Mod SDK 变更记录

<a id="160"></a>

## 1.6.0 预览 · 2026-12-16

- [插件打包工具](package_workshop.py)和[角色包工具](character-packs.md)支持 `--required-dlc` 与 `--optional-dlc`。支持子涵（5251570）和支持者（5066260）两项官方 DLC。未声明时保持旧清单格式。
- [DLC 授权示例](examples/managed-dlc/README.md)展示如何使用 `WorkshopDlc.Query` 读取授权，以及如何通过 `WorkshopEvents.DlcChanged` 响应变化。只有 `owned` 表示已确认拥有。游戏内角色解锁进度单独判断。
- 使用新接口时声明 `WorkshopHost.ApiVersion16`、`host` 能力和 `host_result` 事件。旧 Mod 可以保留原来的最低 API 版本。程序集标识版本继续使用 `1.0.0.0`。

SDK 和 Steam 游戏分别更新。使用新清单字段或接口前，请确认目标游戏版本支持宿主 API 1.6.0。旧版游戏可能拒绝加载新包，或无法执行声明的 DLC 限制。详见[授权与兼容说明](host-api.md#workshop-dlc)。

<a id="151"></a>

## 1.5.1 预览 · 2026-12-01

这是 SDK 构建版本，不是 Steam 游戏更新。宿主扩展协议仍为 `1.5.0`，MOD 继续按所用功能声明最低 API 版本；使用这批扩展时仍声明 `WorkshopHost.ApiVersion15`。SDK 的 .NET 程序集标识版本保持 `1.0.0.0`。

### 本版改动

| 范围 | 改了什么 | 作者如何使用 |
| --- | --- | --- |
| 桌面动画与领域演出 | 新增 `WorkshopDesktopEffects`：独立动画可在请求执行时的鼠标落点或指定桌面点位播放、停止；领域沿用 `desktop_effect.bind_domain` / `desktop_effect.unbind_domain`。每次从原版入口触发，普通层使用该招原版的桌宠锚点。 | 人物和 Wiki 立绘背景用普通层，各自编排偏移与等比缩放；独立黑幕用 `cover_bounds=true`，保持 `x=0, y=0, scale=1`，只编排 `opacity`，由宿主以领域范围中心等比铺满。锚点或素材不可用时回退原版。不使用单独的桌宠绑定操作，也没有宿主 `1.5×` 参数。见[领域演出协议](host-extensions.md#desktop-effects)。 |
| 完整角色包（`character_pack`） | 新增独立的离线合包和预检工具。保留 schema v1，将同一皮肤的人物、动作和对白合包，重建文件清单与 SHA-256，把包内角色引用的 `character_pack_id` 留空或省略。 | 用 [角色包工具](package_character_pack.py) 的 `merge` / `preflight`。整目录最多 1 GiB（含清单及预览）；清单最多 8 MiB / 32,768 项，角色定义最多 2 MiB，普通单文件最多 8 MiB，预览最多 1 MiB；每段最多 48 帧。这套目录预算不适用于动作分包、对白分包或 C# 插件。见[角色包作者指南](character-packs.md)。 |
| C# 插件打包（`managed_mod`） | 现有打包工具的独立 DLL 上限由 4 MiB 提高到 8 MiB；预览上限仍为 1 MiB。 | 继续用 [C# 打包工具](package_workshop.py)。只有支持扩容的游戏构建才可使用 8 MiB DLL，并受最多 32 个内嵌资源、每项最多 4 MiB 的独立宿主限制。打包成功不等于目标游戏能加载。 |

### 验证范围

- **SDK 本地验证：** SDK 和 13 个示例均通过 Release 编译（需要外部图片的示例用临时测试图）。角色包 19 项测试通过，W 流畅版原皮（22 个分包）和恍惚（25 个分包）均通过本地预检；候选素材不进入 SDK 仓库。C# 打包工具接受恰好 8 MiB 的 DLL 测试数据，多 1 字节拒绝；这不是宿主加载验证。
- **嘉豪宿主验证：** Windows 嘉豪 `0.1.29` 本地源码工作版从两个原版领域按钮触发，用测试图层验证了桌宠锚点和满幅黑幕；不是 W C# 替换素材的整体验收。同版本的角色包扩容工作版另用两个 W 完整角色包验证了本地导入与播放，和 C# 领域绑定是不同路径。两项都不代表已发行的 `0.1.29` 或 Steam 测试分支已支持；仅能发现绑定操作也不能证明宿主已采用新锚点行为。
- **Steam 待验收：** 在包含对应宿主改动的 Steam 构建里，才验收从无量豪柱原版入口触发的定位、满幅黑幕和原版回退，以及完整角色包的独立导入与播放。这次 SDK 版本调整不发布 Steam 构建。

## 1.5.0 接口草案

增加独立画布窗口、宿主模板特效实例和宿主配置组，并提供「夜场牌局」示例。这些能力继续沿用 [1.5.0 宿主扩展协议](host-extensions.md)，需要对应的宿主实现。

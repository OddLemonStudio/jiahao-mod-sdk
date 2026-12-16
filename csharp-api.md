# C# 具名方法参考

简体中文 · [English](README.en.md#c-api)

按业务类查找可直接调用的 C# 方法。签名列包含参数类型和默认值，具体取值、单位与回调结果列在同一行。
项目引用 `Jiahao.ModSdk.dll` 时，把同目录生成的 `Jiahao.ModSdk.xml` 一起保留，IDE 补全会显示相同的中文参数提示。

使用 1.4.0 中新增的具名方法时，应在 `Describe()` 声明 `ApiVersion = WorkshopHost.TypedApiVersion`。

拟议 API 1.5.0 新增 `WorkshopCanvasWindows`、`WorkshopVisualEffects`、`WorkshopDesktopEffects` 和 `WorkshopHostSettings`。使用时在 `Describe()` 声明 `ApiVersion = WorkshopHost.ApiVersion15`。参数、事件和回执见[扩展协议草案](host-extensions.md)。

SDK 1.6.0 预览版增加了 [DLC 授权查询和变更通知](#workshop-dlc)。这些接口需要支持 API 1.6.0 的游戏版本。只使用旧接口时可以保留原来的最低 API 版本。

## 调用和回调

从 `OnEvent()` 返回相应方法创建的 `WorkshopCommand`。宿主操作在后续帧通过 `WorkshopEvents.HostResult` 返回结果，
用 `WorkshopHost.TryReadResult` 读取 `RequestId`、`Ok`、`Error` 和 `Data`。例如把下面的命令放进 `OnEvent()` 返回值。

```csharp
return [WorkshopInventory.Grant("reward", itemId: "postcard", quantity: 2)];
```

`requestId` 用于关联结果，同批命令内唯一，允许 1–64 个 ASCII 字母、数字、下划线和短横线，首位用字母或下划线。
经济事务的 `transactionId` 是可选的业务去重键。使用相同值重试同一事务可以避免重复结算。直接玩法命令按事件批次执行，
由各方法标明后续事件。持久化、尺寸与错误详情见[宿主协议参考](host-api.md)。

## 按功能查找

- [宿主发现与依赖](#host-discovery)
- [DLC 授权](#workshop-dlc)
- [宿主扩展 API 1.5.0 草案](#host-extensions-15)
- [宿主方法补丁](#typed-method-patches)
- [社区档案、物品与交易](#community-economy)
- [角色、对白、动作与任务](#authored-content)
- [菜单、窗口与桌面布局](#menus-and-windows)
- [设置和设计页](#settings-and-design)
- [桌宠与桌面界面](#desktop-pets)
- [本地练习牌桌](#practice-tables)
- [玩法页面、输入与画布](#mode-and-canvas)
- [计时、存档、音频与对话命令](#mode-services)
- [参数类型与枚举](#parameter-types)
- [事件和能力](#events-and-capabilities)

<a id="host-discovery"></a>

## 宿主发现与依赖

### `WorkshopHost`

请求游戏服务。宿主会在后续帧返回结果。 [源码](sdk/WorkshopHost.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand ListOperations(string requestId)` | 查询当前游戏版本支持的宿主操作，按名称排序。 | 请求命令。成功回调的 `operations` 为操作名称列表。 |
| `WorkshopCommand CheckOperation(string requestId, string operation)` | 检查当前宿主是否识别指定操作。<br>`operation` — 要检查的宿主操作名，例如 `pet_ui.snapshot`。 | 请求命令。成功回调含 `operation` 和布尔值 `supported`。 |
| `WorkshopCommand GetEnvironment(string requestId)` | 读取游戏宿主的 API 版本、当前语言、界面缩放和平台。 | 请求命令。成功回调含 `api_version`、`locale`、`interface_scale` 和 `platform`。 |
| `WorkshopCommand GetMetrics(string requestId)` | 读取本 Mod 截至本次请求前的调用统计。 | 请求命令。成功回调含请求数 `requests`、失败数 `failures` 和上次耗时 `last_duration_us`（微秒）。 |
| `bool TryReadResult(WorkshopEvent @event, out WorkshopHostResult result)` | 尝试从 `host_result` 事件中读取请求结果。<br>`event` — 宿主传给 OnEvent 的事件。<br>`result` — 识别成功时填充结果，失败时为默认值。 | 事件符合宿主结果格式时为 true。操作是否成功见 `WorkshopHostResult.Ok`。 |

### `WorkshopPackages`

读取已加载 Mod 的包信息，预检版本和依赖。 [源码](sdk/WorkshopPackages.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Inspect(string requestId, string? modId = null)` | 读取当前 Mod 或指定 Mod 的公开信息。<br>`modId` — 目标 Mod 的稳定 ID。省略时使用当前 Mod。 | 请求命令。成功回调含包元数据、启用状态和可用状态。 |
| `WorkshopCommand Preview(string requestId, string modId, string version = "1.0.0", string apiVersion = "1.0.0", IReadOnlyList<WorkshopDependency>? dependencies = null)` | 用当前已选包预检一个候选 Mod 的版本和依赖。<br>`modId` — 要预检的 Mod ID。<br>`version` — 候选包版本，格式为 major.minor.patch，默认 1.0.0。<br>`apiVersion` — 候选要求的最低宿主 API 版本，默认 1.0.0。<br>`dependencies` — 候选包依赖，省略时按无依赖处理。 | 请求命令。成功回调含候选 `status`、`ordered_ids` 和 `diagnostics`。 |

### `WorkshopMethodPatches`

查询支持的方法补丁和本 Mod 的补丁错误。 [源码](sdk/WorkshopMethodPatches.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand ListMethods(string requestId)` | 列出允许打补丁的宿主方法及补丁阶段。 | 请求命令。成功回调含 `methods` 和 `stages`。 |
| `WorkshopCommand GetStatus(string requestId)` | 读取当前 Mod 的补丁失败记录。 | 请求命令。成功回调的 `failures` 中每条记录含补丁 ID、方法、阶段及错误。 |

<a id="workshop-dlc"></a>

## DLC 授权

### `WorkshopDlc`

在 `Describe()` 中声明 `ApiVersion = WorkshopHost.ApiVersion16`、能力 `WorkshopCapabilities.Host` 和事件 `WorkshopEvents.HostResult`。[源码](sdk/WorkshopDlc.cs) · [打包参数和完整示例](host-api.md#workshop-dlc) · [English](host-api.en.md#workshop-dlc)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Query(string requestId, int appId)` | 查询官方 DLC 授权。可传 `WorkshopDlc.Zihan`（5251570）或 `WorkshopDlc.Supporter`（5066260）。 | `dlc.query` 的成功回调包含整数 `app_id` 和字符串 `state`。其他 ID 返回 `invalid_arguments`。 |

每次加载时重新查询。只有 `owned` 表示确认拥有。`missing` 表示未拥有，`unknown` 表示暂时无法验证。后两种状态都应关闭对应的可选内容，保留基础玩法。拥有 DLC 后仍可能需要在游戏内解锁角色。

订阅 `WorkshopEvents.DlcChanged`（`dlc_changed`）以接收运行期间的授权变化。`WorkshopEvent.Fields["app_id"]` 和 `WorkshopEvent.Fields["state"]` 都是字符串。必需 DLC 授权失效时宿主会停用 Mod，请勿依赖插件收到最后一次事件来执行清理。

<a id="host-extensions-15"></a>

## 宿主扩展 API 1.5.0 草案

以下客户端封装要求支持对应操作的嘉豪宿主。它们提供通用构件；可用模板、目标层和配置组由游戏目录决定。完整请求字段和生命周期见[宿主扩展协议](host-extensions.md)。

### `WorkshopCanvasWindows`

可从 HOHO 菜单、快捷按钮或其他 Mod 事件打开独立画布窗口，适用于牌桌、预览器和交互工具。`WorkshopCanvas.Draw` 的图元坐标采用 `layout.ContentSize`。

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Open(string requestId, string windowId, string title, WorkshopCanvasWindowSize preferredSize, WorkshopCanvasWindowSize minimumSize)` | 打开或聚焦当前 Mod 同 ID 窗口；宿主返回实际内容尺寸和新会话令牌。 | `canvas_window.open` 回执；用 `TryReadOpened` 读取布局。 |
| `WorkshopCommand Draw(string requestId, WorkshopCanvasWindowLayout layout, IReadOnlyList<WorkshopCommand> commands)` | 把 `WorkshopCanvas` 图元绘制到指定会话和布局版本。 | `canvas_window.draw` 回执；旧会话或布局被拒绝。 |
| `WorkshopCommand SetTicks(string requestId, WorkshopCanvasWindowSession session, int frequencyHz)` | 按指定频率启用计时；传 `0` 停止。需声明 timers 能力。 | `canvas_window.set_ticks` 回执及实际频率。 |
| `WorkshopCommand Close(string requestId, WorkshopCanvasWindowSession session)` | 关闭指定会话。 | `canvas_window.close` 回执。 |
| `bool TryReadOpened(WorkshopHostResult result, out WorkshopCanvasWindowLayout layout)` | 读取打开或聚焦回执中的实际布局。 | 布局合法时为 true。 |
| `bool TryReadResized(WorkshopEvent @event, out WorkshopCanvasWindowLayout layout)` | 读取尺寸或缩放变化后的布局。 | 布局事件合法时为 true。 |
| `bool TryReadSession(WorkshopEvent @event, out WorkshopCanvasWindowSession session)` | 读取窗口事件的窗口 ID 和会话 ID。 | 事件属于独立画布窗口时为 true。 |

### `WorkshopVisualEffects`

模板和参数范围由 `ListTemplates` 返回；实例属于当前 Mod，并使用独立快捷按钮或其他 Mod 界面控制。

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand ListTemplates(string requestId, int offset = 0)` | 分页读取效果模板、目标层和参数描述。 | 模板目录和下一页偏移。 |
| `WorkshopCommand ListInstances(string requestId, int offset = 0)` | 分页读取当前 Mod 的效果实例。 | 实例快照和下一页偏移。 |
| `WorkshopCommand Create(string requestId, string id, string template, string target, IReadOnlyDictionary<string, object>? parameters = null)` | 从模板创建默认关闭的归属实例。 | 实例快照。 |
| `WorkshopCommand UpdateParameters(string requestId, string id, IReadOnlyDictionary<string, object> parameters)` | 原子更新多个效果参数。 | 应用后的实例快照。 |
| `WorkshopCommand SetEnabled(string requestId, string id, bool enabled)` | 请求切换效果，并以宿主回执为准更新界面状态。 | 实际启用状态和实例快照。 |
| `WorkshopCommand Remove(string requestId, string id)` | 移除当前 Mod 的实例。 | 已移除的实例 ID。 |

### `WorkshopDesktopEffects`

播放 Mod 内嵌的透明 PNG 或序列帧，也可为原版领域绑定独立演出。须声明 `host` 和 `images`。具体动画格式、坐标、错误和生命周期见[桌面动画与领域演出协议](host-extensions.md#desktop-effects)。

| 方法签名 | 用途 |
| --- | --- |
| `WorkshopCommand PlayAtCursor(string requestId, string id, WorkshopDesktopEffectClip clip)` | 宿主在执行每次播放请求时采样当前鼠标位置，在该点播放一次。 |
| `WorkshopCommand PlayAtDesktopPoint(string requestId, string id, int x, int y, WorkshopDesktopEffectClip clip)` | 在指定虚拟桌面物理像素坐标播放一次。 |
| `WorkshopCommand Stop(string requestId, string id)` | 停止当前 Mod 按 ID 启动的独立播放。 |
| `WorkshopCommand BindDomain(string requestId, string domain, WorkshopDesktopEffectClip clip)` | 绑定 `FumoYuhaoziDomain` 或 `WulianghaozhuDomain` 的演出，从下一次官方领域触发生效。在支持新锚点行为的构建中，普通层使用该招原版的桌宠锚点，黑幕铺满领域范围。 |
| `WorkshopCommand UnbindDomain(string requestId, string domain)` | 释放绑定并回收该 Mod 在此领域播放的动画。 |

```csharp
var clip = new WorkshopDesktopEffectClip(1000, new[]
{
    new WorkshopDesktopEffectLayer(new[] { new WorkshopDesktopEffectFrame("marker", 1000) })
});
return new[] { WorkshopDesktopEffects.PlayAtCursor("play_marker", "marker_1", clip) };
```

### `WorkshopHostSettings`

可扩展官方只读设置目录或成组覆盖，不为每个业务领域设计一套专用方法。具体组、字段和选项由宿主公开。

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand ListGroups(string requestId, int offset = 0)` | 分页查找当前 Mod 可访问的配置组和字段描述。 | 组目录和下一页偏移。 |
| `WorkshopCommand ListOptions(string requestId, string group, string field, int offset = 0)` | 查询某个枚举或列表字段的可选值。 | 选项和下一页偏移。 |
| `WorkshopCommand GetGroup(string requestId, string group)` | 读取当前生效值、只读状态和覆盖归属。 | 配置组快照。 |
| `WorkshopCommand ApplyOverride(string requestId, string group, IReadOnlyDictionary<string, object> values)` | 原子申请或更新一组字段，遵循宿主授权及覆盖策略。 | 完整校验并应用后的快照。 |
| `WorkshopCommand ClearOverride(string requestId, string group)` | 释放由当前 Mod 持有的会话覆盖。 | 释放后的配置组快照。 |
<a id="typed-method-patches"></a>

## 宿主方法补丁

### `WorkshopDealerDecisionPatch`

二十一点庄家要牌判断的固定补丁入口。 [源码](sdk/WorkshopMethodPatches.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopMethodPatch Declare(WorkshopMethodStage stage)` | 声明参与庄家要牌判断。<br>`stage` — Before 修改参数，Replace 替换结果，After 修改已有结果。 | 添加到 DescribeMethodPatches 返回列表的声明。 |
| `bool TryReadArguments(WorkshopMethodContext context, out WorkshopDealerDecisionArguments arguments)` | 识别庄家要牌回调并读取其参数，适用于三个阶段。<br>`context` — 宿主传给 PatchMethod 的上下文。<br>`arguments` — 读取成功时填充的庄家判断参数。 | 目标匹配且参数有效时为 true。 |
| `bool TryReadResult(WorkshopMethodContext context, out bool value)` | 读取当前庄家要牌结果。Before 尚无结果，Replace 在前序补丁未提供结果时也没有结果。<br>`context` — 宿主传给 PatchMethod 的上下文。<br>`value` — 读取成功时为当前的要牌决定。 | 匹配目标、阶段允许且存在有效结果时为 true。 |
| `WorkshopMethodOutcome SetArguments(int total, bool soft, int standTotal, bool dealerHitsSoft17)` | 在 Before 阶段替换庄家判断的完整参数。<br>`total` — 当前总点数，范围 0–40。<br>`soft` — 当前是否为软牌。<br>`standTotal` — 停牌点数，范围 12–20。<br>`dealerHitsSoft17` — 庄家是否在软 17 要牌。 | 从 Before 回调返回的参数替换结果。 |
| `WorkshopMethodOutcome SetResult(bool value)` | 在 Replace 或 After 阶段设置庄家的要牌决定。<br>`value` — true 表示继续要牌，false 表示停牌。 | 从 Replace 或 After 回调返回的结果替换值。 |

### `WorkshopHandPayoutPatch`

二十一点手牌派彩的固定补丁入口。 [源码](sdk/WorkshopMethodPatches.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopMethodPatch Declare(WorkshopMethodStage stage)` | 声明参与手牌派彩计算。<br>`stage` — Before 修改参数，Replace 替换结果，After 修改已有结果。 | 添加到 DescribeMethodPatches 返回列表的声明。 |
| `bool TryReadArguments(WorkshopMethodContext context, out WorkshopHandPayoutArguments arguments)` | 识别手牌派彩回调并读取参数，适用于三个阶段。<br>`context` — 宿主传给 PatchMethod 的上下文。<br>`arguments` — 读取成功时填充的派彩参数。 | 目标匹配且参数有效时为 true。 |
| `bool TryReadResult(WorkshopMethodContext context, out int value)` | 读取当前派彩金额。Before 尚无结果，Replace 在前序补丁未提供结果时也没有结果。<br>`context` — 宿主传给 PatchMethod 的上下文。<br>`value` — 读取成功时为当前派彩金额，范围 0–2147483647。 | 匹配目标、阶段允许且存在有效结果时为 true。 |
| `WorkshopMethodOutcome SetArguments(WorkshopPayoutOutcome outcome, int wager, int naturalNumerator, int naturalDenominator)` | 在 Before 阶段替换派彩计算的完整参数。<br>`outcome` — 当前手牌的输赢类型。<br>`wager` — 下注金额，范围 0–1000000000，单位沿用当前练习桌。<br>`naturalNumerator` — 天然二十一点派彩分子，范围 1–10。<br>`naturalDenominator` — 天然二十一点派彩分母，范围 1–10。 | 从 Before 回调返回的参数替换结果。 |
| `WorkshopMethodOutcome SetResult(int value)` | 在 Replace 或 After 阶段设置派彩金额。<br>`value` — 派彩金额，范围 0–2147483647，单位沿用当前练习桌。 | 从 Replace 或 After 回调返回的结果替换值。 |

### `WorkshopBubbleTextPatch`

作者气泡文字的固定补丁入口。 [源码](sdk/WorkshopMethodPatches.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopMethodPatch Declare(WorkshopMethodStage stage)` | 声明参与作者气泡文字处理。<br>`stage` — Before 修改传入文字，Replace 替换结果，After 修改已有文字。 | 添加到 DescribeMethodPatches 返回列表的声明。 |
| `bool TryReadArguments(WorkshopMethodContext context, out string text)` | 识别作者气泡回调并读取传入文字，适用于三个阶段。<br>`context` — 宿主传给 PatchMethod 的上下文。<br>`text` — 读取成功时为传入文字，UTF-8 编码最多 8192 字节。 | 目标匹配且参数有效时为 true。 |
| `bool TryReadResult(WorkshopMethodContext context, out string text)` | 读取当前气泡文字结果。Before 尚无结果，Replace 在前序补丁未提供结果时也没有结果。<br>`context` — 宿主传给 PatchMethod 的上下文。<br>`text` — 读取成功时为当前气泡文字。 | 匹配目标、阶段允许且存在有效结果时为 true。 |
| `WorkshopMethodOutcome SetArguments(string text)` | 在 Before 阶段替换传入的气泡文字。<br>`text` — 替换文字，UTF-8 编码最多 8192 字节。 | 从 Before 回调返回的参数替换结果。 |
| `WorkshopMethodOutcome SetResult(string text)` | 在 Replace 或 After 阶段设置最终气泡文字。<br>`text` — 最终文字，UTF-8 编码最多 8192 字节。 | 从 Replace 或 After 回调返回的结果替换值。 |

<a id="community-economy"></a>

## 社区档案、物品与交易

### `WorkshopProfile`

读取和结算当前 Mod 独立保存的社区档案。 [源码](sdk/WorkshopEconomy.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Read(string requestId)` | 读取社区资金、豪逸、股票持仓和档案修订号。 | 请求命令。host_result 的 Data 包含 dollars_tenths、current_haoyi、peak_haoyi、stock_holdings 和 revision。 |
| `WorkshopCommand History(string requestId, int offset = 0)` | 分页读取社区档案的交易历史，每次最多 12 条。<br>`offset` — 从零开始的记录偏移，范围为 0 至 1000000，默认为 0。 | 请求命令。host_result 的 Data 包含 records、count 和 net_tenths。 |
| `WorkshopCommand Credit(string requestId, int amountTenths, string transactionId = "")` | 给当前 Mod 的社区账户增加资金。<br>`amountTenths` — 入账金额，以十分之一刀乐为单位，范围为 1 至 9999999。<br>`transactionId` — 用于重试去重的稳定业务 ID，1 至 64 个小写字母、数字、点、下划线或短横线，首字符为字母或数字。默认空字符串，由宿主生成。 | 请求命令。host_result 的 Data 是事务回执，包含 success、reason、transaction_id 及资金变更。 |
| `WorkshopCommand Spend(string requestId, int amountTenths, string transactionId = "")` | 从当前 Mod 的社区账户扣除资金，余额不足时由宿主拒绝。<br>`amountTenths` — 支出金额，以十分之一刀乐为单位，范围为 1 至 9999999。<br>`transactionId` — 重试同一业务时复用的事务 ID，语法同 Credit 的 transactionId。默认空字符串，由宿主生成。 | 请求命令。host_result 的 Data 是事务回执，包含 success、reason、transaction_id 及资金变更。 |

### `WorkshopInventory`

定义和管理当前 Mod 的社区物品及持有数量。 [源码](sdk/WorkshopEconomy.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, string name, string description = "", WorkshopItemType itemType = WorkshopItemType.Collectible, int stackLimit = 99, int haoyiReward = 0)` | 持久注册物品定义。相同 ID 的定义须保持一致，最多注册 64 种物品。<br>`id` — Mod 内的物品 ID，1 至 64 个小写字母、数字、点、下划线或短横线，首字符为字母或数字。<br>`name` — 物品显示名称，非空且最多 96 个字符。<br>`description` — 物品描述，最多 500 个字符，默认为空字符串。<br>`itemType` — 物品用途，默认为普通收藏品。<br>`stackLimit` — 堆叠上限，范围为 1 至 999，默认为 99。消耗品须大于 1。<br>`haoyiReward` — 每份消耗品的豪意奖励，范围为 0 至 999999，默认为 0。 | 请求命令。host_result 的 Data 包含带 sdk 命名空间的 id 和输入的 local_id。 |
| `WorkshopCommand List(string requestId, int offset = 0)` | 分页读取社区背包，每页最多 12 项，并包含物品数量。<br>`offset` — 从零开始的偏移，范围为 0 至 1000000，默认为 0。继续分页时使用上次结果的 next_offset。 | 请求命令。host_result 的 Data 包含 items、count、offset 和 next_offset。 |
| `WorkshopCommand Grant(string requestId, string itemId, int quantity = 1, string transactionId = "")` | 向社区背包发放已注册的物品，受物品堆叠上限约束。<br>`itemId` — 注册时使用的 Mod 本地物品 ID。<br>`quantity` — 发放数量，范围为 1 至 999，默认为 1。唯一物品每次只能发放 1 个。<br>`transactionId` — 重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。 | 请求命令。host_result 的 Data 是包含物品变更的事务回执。 |
| `WorkshopCommand Consume(string requestId, string itemId, int quantity = 1, string transactionId = "")` | 从社区背包消耗可堆叠物品，数量不足时由宿主拒绝。<br>`itemId` — 注册时使用的 Mod 本地物品 ID，物品堆叠上限须大于 1。<br>`quantity` — 消耗数量，范围为 1 至 999，默认为 1。<br>`transactionId` — 重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。 | 请求命令。host_result 的 Data 是包含物品变更的事务回执。 |
| `WorkshopCommand Use(string requestId, string itemId, int quantity = 1, string transactionId = "")` | 使用已注册的消耗品，扣除社区库存并发放对应的社区豪意奖励。<br>`itemId` — 已注册为 Consumable 的 Mod 本地物品 ID。<br>`quantity` — 使用数量，范围为 1 至 999，默认为 1。<br>`transactionId` — 重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。 | 请求命令。host_result 的 Data 是包含库存和豪意奖励变更的事务回执。 |

### `WorkshopShop`

定义和购买当前 Mod 的社区商店商品。 [源码](sdk/WorkshopEconomy.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, string itemId, int priceTenths, int quantity = 1)` | 持久注册商品。其物品须已注册，相同 ID 的定义须保持一致，最多注册 64 个商品。<br>`id` — Mod 内商品 ID，语法同 WorkshopInventory.Register 的 id。<br>`itemId` — 已注册物品的 Mod 本地 ID。<br>`priceTenths` — 每份商品的售价，以十分之一刀乐为单位，范围为 0 至 9999999。<br>`quantity` — 一份商品内的物品数量，范围为 1 至 999，默认为 1。 | 请求命令。host_result 的 Data 包含带 sdk 命名空间的商品 id 和输入的 local_id。 |
| `WorkshopCommand List(string requestId, int offset = 0)` | 分页读取社区商店商品、价格、锁定原因和可购买数量，每页最多 12 项。<br>`offset` — 从零开始的偏移，范围为 0 至 1000000，默认为 0。继续分页时使用 next_offset。 | 请求命令。host_result 的 Data 包含 offers、count、offset 和 next_offset。 |
| `WorkshopCommand Purchase(string requestId, string offerId, int quantity = 1, string transactionId = "")` | 使用社区资金购买指定商品，宿主统一结算资金、背包和奖励。<br>`offerId` — 注册商品时使用的 Mod 本地商品 ID。<br>`quantity` — 购买份数，范围为 1 至 99，默认为 1。实际获得物品数量为份数乘以商品内数量。<br>`transactionId` — 重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。 | 请求命令。host_result 的 Data 是包含资金、背包和奖励变更的事务回执。 |

### `WorkshopWork`

查询和结算当前 Mod 的社区工作活动。 [源码](sdk/WorkshopEconomy.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Status(string requestId)` | 查询社区工作是否可开始以及剩余冷却所需的时间信息。 | 请求命令。host_result 的 Data 包含 dollars_tenths、cooldown_until、now_unix 和 available，时间均为 Unix 秒。 |
| `WorkshopCommand Start(string requestId, int stakeTenths, string transactionId = "")` | 使用社区资金投入一次工作，并按宿主工作规则结算。<br>`stakeTenths` — 投入金额，以十分之一刀乐为单位，范围为 1 至 9999999。<br>`transactionId` — 重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。 | 请求命令。host_result 的 Data 是包含工作结果与资金变更的事务回执。 |

### `WorkshopStocks`

读取历史行情并使用当前 Mod 的社区资金和持仓进行股票交易。 [源码](sdk/WorkshopEconomy.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand List(string requestId)` | 读取宿主支持的股票 ID 目录。 | 请求命令。host_result 的 Data 包含 stock_ids。 |
| `WorkshopCommand History(string requestId, string stockId, int offset = 0, int limit = 12)` | 分页读取指定股票的历史 K 线。<br>`stockId` — List 返回的股票 ID。<br>`offset` — 第一根 K 线的从零开始的偏移，范围为 0 至 count 减 1，默认为 0。<br>`limit` — 本次读取的 K 线数量，范围为 1 至 12，默认为 12。 | 请求命令。host_result 的 Data 包含 candles、count 和 dataset_id。价格字段以美分计，timestamp_unix 以 Unix 秒计。 |
| `WorkshopCommand Account(string requestId)` | 读取当前 Mod 的社区资金、豪逸、持仓和档案修订号。 | 请求命令。host_result 的 Data 包含 dollars_tenths、current_haoyi、peak_haoyi、stock_holdings 和 revision。 |
| `WorkshopCommand Quote(string requestId, string stockId, int quantity = 1, WorkshopStockSide side = WorkshopStockSide.Buy)` | 读取当前社区账户可执行的股票买卖报价，宿主校验资金或持仓。<br>`stockId` — List 返回的股票 ID。<br>`quantity` — 买卖股数，范围为 1 至 999999，默认为 1。<br>`side` — 买卖方向，默认为买入。 | 请求命令。host_result 的 Data 包含市场修订号、报价修订号、价格、费用及预期资金和持仓变更。价格以美分计，fee_tenths 和 settlement_tenths 以十分之一刀乐计。 |
| `WorkshopCommand Order(string requestId, string stockId, int quantity = 1, WorkshopStockSide side = WorkshopStockSide.Buy, string transactionId = "")` | 以宿主执行时的最新报价提交股票买卖，并统一结算社区账户。<br>`stockId` — List 返回的股票 ID。<br>`quantity` — 买卖股数，范围为 1 至 999999，默认为 1。<br>`side` — 买卖方向，默认为买入。<br>`transactionId` — 重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。 | 请求命令。host_result 的 Data 是包含资金和持仓变更、价格与修订号的成交事务回执。 |

<a id="authored-content"></a>

## 角色、对白、动作与任务

### `WorkshopCharacters`

管理当前 Mod 的角色资料。每类内容最多 24 条，单条记录最多 1024 个 UTF-8 字节。 [源码](sdk/WorkshopContent.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, string name, string portraitAsset = "")` | 注册或更新角色资料，供对白显示说话者名称及作者页面引用头像。<br>`id` — 当前 Mod 内的角色 ID。以字母或下划线开头，后续可包含字母、数字、下划线或短横线，最多 64 字符。<br>`name` — 非空角色名称，最多 128 个 UTF-8 字节。<br>`portraitAsset` — 供作者绘制时引用的头像资源 ID，默认空字符串。 | 待宿主执行的命令。host_result 成功数据包含 id、name 和 portrait_asset。 |
| `WorkshopCommand List(string requestId, int offset = 0, int limit = 8)` | 按 ID 排序读取当前 Mod 的角色资料。<br>`offset` — 起始偏移量，范围 0–24，默认 0。<br>`limit` — 本页最多读取的记录数，范围 1–8，默认 8。 | 待宿主执行的命令。host_result 成功数据包含 entries、total 和 next_offset；末页的 next_offset 为 -1。 |

### `WorkshopDialogue`

管理当前 Mod 的对白，并请求桌宠以气泡显示已注册的对白。 [源码](sdk/WorkshopContent.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, string text, string characterId = "")` | 注册或更新一条持久保存的对白。<br>`id` — 当前 Mod 内的对白 ID，最多 64 字符，使用稳定内容键格式。<br>`text` — 非空对白文本，最多 512 个 UTF-8 字节。<br>`characterId` — 当前 Mod 已注册的说话者角色 ID，默认空字符串。指定角色后，气泡会显示其名称。 | 待宿主执行的命令。host_result 成功数据包含 id、text 和 character_id。 |
| `WorkshopCommand List(string requestId, int offset = 0, int limit = 8)` | 按 ID 排序读取当前 Mod 的对白。<br>`offset` — 起始偏移量，范围 0–24，默认 0。<br>`limit` — 本页最多读取的记录数，范围 1–8，默认 8。 | 待宿主执行的命令。host_result 成功数据包含 entries、total 和 next_offset；末页的 next_offset 为 -1。 |
| `WorkshopCommand Show(string requestId, string id)` | 请求桌宠显示已注册的对白气泡，成功时发送 dialogue_shown 事件。<br>`id` — 当前 Mod 已注册的对白 ID。 | 待宿主执行的命令。host_result 成功数据包含 id；无法显示时返回 presentation_unavailable。 |

### `WorkshopActions`

把当前 Mod 的动作 ID 关联到现有内容包中的表演。 [源码](sdk/WorkshopContent.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, string packId, string actionId)` | 注册或更新一项内容包表演引用。<br>`id` — 当前 Mod 内的动作 ID，最多 64 字符，使用稳定内容键格式。<br>`packId` — 现有内容包的 ID，非空，最多 128 个 UTF-8 字节。<br>`actionId` — 内容包中的表演 ID，非空，最多 128 个 UTF-8 字节。 | 待宿主执行的命令。host_result 成功数据包含 id、pack_id 和 action_id。 |
| `WorkshopCommand List(string requestId, int offset = 0, int limit = 8)` | 按 ID 排序读取当前 Mod 的表演引用。<br>`offset` — 起始偏移量，范围 0–24，默认 0。<br>`limit` — 本页最多读取的记录数，范围 1–8，默认 8。 | 待宿主执行的命令。host_result 成功数据包含 entries、total 和 next_offset；末页的 next_offset 为 -1。 |
| `WorkshopCommand Play(string requestId, string id)` | 请求播放已注册的表演，成功时发送 action_played 事件。<br>`id` — 当前 Mod 已注册的动作 ID，对应内容包须已启用且表演可用。 | 待宿主执行的命令。host_result 成功数据包含 id；表演不可用时返回 action_unavailable。 |

### `WorkshopTasks`

管理当前 Mod 独立保存的任务及到期提醒。 [源码](sdk/WorkshopContent.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, string title, long dueUnix = 0)` | 注册或更新任务。重新注册保留完成状态，截止时间相同时保留提醒状态。<br>`id` — 当前 Mod 内的任务 ID，最多 64 字符，使用稳定内容键格式。<br>`title` — 非空任务标题，最多 256 个 UTF-8 字节。<br>`dueUnix` — 截止时间的 Unix 秒数，范围 0–4000000000，默认 0，表示没有定时提醒。 | 待宿主执行的命令。host_result 成功数据包含 id、title、due_unix、completed 和 reminded。 |
| `WorkshopCommand List(string requestId, int offset = 0, int limit = 8)` | 按 ID 排序读取当前 Mod 的任务及完成、提醒状态。<br>`offset` — 起始偏移量，范围 0–24，默认 0。<br>`limit` — 本页最多读取的记录数，范围 1–8，默认 8。 | 待宿主执行的命令。host_result 成功数据包含 entries、total 和 next_offset；末页的 next_offset 为 -1。 |
| `WorkshopCommand Complete(string requestId, string id)` | 完成已注册任务并停止其定时提醒。首次完成时发送 task_completed 事件。<br>`id` — 当前 Mod 已注册的任务 ID；重复完成会返回现有完成记录。 | 待宿主执行的命令。host_result 成功数据包含已完成任务的 id、title、due_unix、completed 和 reminded。 |
| `WorkshopCommand Delete(string requestId, string id)` | 删除当前 Mod 已注册的任务及其提醒记录。<br>`id` — 当前 Mod 已注册的任务 ID。 | 待宿主执行的命令。host_result 成功数据包含 id；记录不存在时返回 entry_not_found。 |

### `WorkshopSchedule`

检查当前 Mod 任务的到期提醒；宿主也会每秒自动检查活跃 Mod。 [源码](sdk/WorkshopContent.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Poll(string requestId)` | 按当前系统 Unix 时间检查并发送到期任务提醒，同时保存已提醒状态。 | 待宿主执行的命令。host_result 成功数据包含 delivered；每项提醒通过 reminder_due 事件通知。 |

### `WorkshopChallenges`

管理当前 Mod 独立保存的挑战目标和累计进度。 [源码](sdk/WorkshopContent.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, string title, int target)` | 注册挑战或更新其标题。已有挑战的目标值固定，重新声明会保留进度。<br>`id` — 当前 Mod 内的挑战 ID，最多 64 字符，使用稳定内容键格式。<br>`title` — 非空挑战标题，最多 256 个 UTF-8 字节。<br>`target` — 目标进度，范围 1–2000000000。已有挑战修改目标会返回 challenge_target_changed。 | 待宿主执行的命令。host_result 成功数据包含 id、title、target 和 progress。 |
| `WorkshopCommand List(string requestId, int offset = 0, int limit = 8)` | 按 ID 排序读取当前 Mod 的挑战及进度。<br>`offset` — 起始偏移量，范围 0–24，默认 0。<br>`limit` — 本页最多读取的记录数，范围 1–8，默认 8。 | 待宿主执行的命令。host_result 成功数据包含 entries、total 和 next_offset；末页的 next_offset 为 -1。 |
| `WorkshopCommand Advance(string requestId, string id, int amount = 1)` | 增加挑战进度，最多达到目标值。进度变化时发送 challenge_progress，首次达到目标时发送 challenge_completed。<br>`id` — 当前 Mod 已注册的挑战 ID。<br>`amount` — 增加的进度，范围 1–2000000000，默认 1。 | 待宿主执行的命令。host_result 成功数据包含 id、title、target 和 progress。 |

### `WorkshopActivity`

管理当前 Mod 运行期间的当前活动；进入其他活动时先发送离开事件，再发送进入事件。 [源码](sdk/WorkshopContent.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Enter(string requestId, string id, string? title = null)` | 进入指定活动。同一活动 ID 再次进入时返回原有活动资料。<br>`id` — 当前 Mod 内的活动 ID，最多 64 字符，使用稳定内容键格式。<br>`title` — 活动标题，非空时最多 128 个 UTF-8 字节。省略时使用活动 ID；空字符串会被宿主拒绝。 | 待宿主执行的命令。host_result 成功数据包含 activity，其字段为 id 和 title。 |
| `WorkshopCommand Leave(string requestId)` | 离开当前活动，有活动时发送 activity_left 事件。 | 待宿主执行的命令。host_result 成功数据包含空的 activity 对象。 |
| `WorkshopCommand Snapshot(string requestId)` | 读取当前活动，不修改活动状态。 | 待宿主执行的命令。host_result 成功数据包含 activity；尚未进入活动时为空对象。 |

### `WorkshopLocale`

注册和解析当前 Mod 的多语言文本。 [源码](sdk/WorkshopContent.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, IReadOnlyDictionary<string, string> translations, string fallback = "en")` | 注册或更新一组翻译，解析时优先精确匹配语言键，再使用回退语言。<br>`id` — 当前 Mod 内的翻译记录 ID，最多 64 字符，使用稳定内容键格式。<br>`translations` — 1–8 个语言键与非空文本的映射。语言键为 1–16 个字母、下划线或短横线，文本最多 256 个 UTF-8 字节。<br>`fallback` — 映射中存在的回退语言键，默认 en。所有记录字段合计最多 1024 个 UTF-8 字节。 | 待宿主执行的命令。host_result 成功数据包含 id、translations 和 fallback。 |
| `WorkshopCommand Resolve(string requestId, string id, string? language = null)` | 解析已注册文本。请求语言缺少翻译时返回该记录的回退文本。<br>`id` — 当前 Mod 已注册的翻译记录 ID。<br>`language` — 请求的语言键，省略时使用宿主当前语言。语言键为 1–16 个字母、下划线或短横线。 | 待宿主执行的命令。host_result 成功数据包含 id、language 和 text，language 保留所请求的语言键。 |

<a id="menus-and-windows"></a>

## 菜单、窗口与桌面布局

### `WorkshopMenu`

在宿主开放的右键菜单挂载点注册菜单。 [源码](sdk/WorkshopMenu.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand ListAnchors(string requestId)` | 列出可供注册使用的稳定挂载点 ID。 | 请求命令。成功的 host_result.Data 包含 anchors 数组。 |
| `WorkshopCommand Register(string requestId, string menuId, IReadOnlyList<WorkshopMenuItem> items, string target = "main")` | 用一次请求新增菜单树，或替换当前 Mod 下同 ID 的菜单树。<br>`menuId` — 当前 Mod 内的菜单树 ID。<br>`items` — 菜单节点。整棵树最多 64 个节点、四层，节点 ID 须唯一。<br>`target` — 挂载点 ID，默认为 main。可调用 ListAnchors 查询。 | 请求命令。成功的 host_result.Data 包含 id。 |
| `WorkshopCommand Unregister(string requestId, string menuId)` | 移除当前 Mod 的菜单树及其菜单项。<br>`menuId` — 要移除的菜单树 ID。 | 请求命令。成功的 host_result.Data 包含 id。 |
| `WorkshopCommand RegisterTree(string requestId, string menuId, IReadOnlyList<WorkshopMenuItem> items, WorkshopMenuTarget target = WorkshopMenuTarget.Main)` | 在指定右键菜单分区注册多级菜单树，同 ID 注册会整体替换旧树。<br>`menuId` — 当前 Mod 内的菜单树 ID。<br>`items` — 菜单节点。整棵树最多 64 个节点、四层，节点 ID 须唯一。<br>`target` — 菜单分区，默认在桌宠右键菜单首页。 | 请求命令。成功的 host_result.Data 包含 id。点击叶子项产生 menu_action。 |
| `WorkshopCommand UnregisterTree(string requestId, string menuId)` | 移除当前 Mod 的整棵菜单树。<br>`menuId` — 要移除的菜单树 ID。 | 请求命令。成功的 host_result.Data 包含 id。 |
| `WorkshopCommand RegisterAction(string requestId, string actionId, string label, bool enabled = true, WorkshopMenuActionTarget target = WorkshopMenuActionTarget.Private)` | 注册或更新一个独立菜单动作，每个 Mod 最多 16 项。<br>`actionId` — 当前 Mod 内的动作 ID，点击后作为 menu_action 的 action_id 返回。<br>`label` — 显示文字，最多 128 个 UTF-8 字节。<br>`enabled` — 动作是否可点击，默认为 true。<br>`target` — 动作挂载位置，默认放在该 Mod 自己的弹出菜单。 | 请求命令。成功的 host_result.Data 包含 id。 |
| `WorkshopCommand UnregisterAction(string requestId, string actionId)` | 移除当前 Mod 的独立菜单动作。<br>`actionId` — 要移除的独立动作 ID。 | 请求命令。成功的 host_result.Data 包含 id。 |
| `WorkshopCommand ListActions(string requestId)` | 按动作 ID 排序列出当前 Mod 的独立菜单动作。 | 请求命令。成功的 host_result.Data.actions 包含 id、label、enabled 和 target。 |
| `WorkshopCommand OpenActions(string requestId)` | 打开当前 Mod 的动作弹出菜单，菜单为空时返回 menu_empty。 | 请求命令。成功的 host_result.Data 包含 actions。点击动作产生 menu_action。 |

### `WorkshopWindows`

创建和管理当前 Mod 拥有的独立桌面窗口。需要声明 host 能力。 [源码](sdk/WorkshopWindows.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Open(string requestId, string windowId, string title = "Mod", string text = "", IReadOnlyList<WorkshopWindowAction>? actions = null)` | 创建窗口，或更新并显示同 ID 窗口。每个 Mod 最多同时拥有四个窗口。<br>`windowId` — 当前 Mod 内的窗口 ID，长度为 1–64，使用小写字母、数字、下划线、短横线、点或冒号。<br>`title` — 窗口标题，最多 128 个 UTF-8 字节，默认为 Mod。<br>`text` — 窗口正文，最多 4096 个 UTF-8 字节，默认为空。<br>`actions` — 最多八个动作按钮，动作 ID 在窗口内须唯一。null 表示没有动作。 | 请求命令。成功的 host_result.Data 包含 id、title、visible、x、y、width 和 height。 |
| `WorkshopCommand Update(string requestId, string windowId, string? title = null, string? text = null, IReadOnlyList<WorkshopWindowAction>? actions = null)` | 更新已有窗口的指定展示字段。传入空动作列表可清除全部动作按钮。<br>`windowId` — 要更新的窗口 ID。<br>`title` — 新标题，最多 128 个 UTF-8 字节。null 保留现有标题。<br>`text` — 新正文，最多 4096 个 UTF-8 字节。null 保留现有正文。<br>`actions` — 新动作列表，最多八项。null 保留现有动作。 | 请求命令。成功的 host_result.Data 包含更新后的窗口几何与展示快照。 |
| `WorkshopCommand Close(string requestId, string windowId)` | 关闭并移除当前 Mod 的窗口，同时产生 reason 为 requested 的 window_closed 事件。<br>`windowId` — 要关闭的窗口 ID。 | 请求命令。成功的 host_result.Data 包含 id。 |
| `WorkshopCommand List(string requestId)` | 按 ID 排序列出当前 Mod 的窗口快照。 | 请求命令。成功的 host_result.Data.windows 包含各窗口的 id、title、visible 和桌面几何。 |
| `WorkshopCommand GetGeometry(string requestId, string windowId)` | 读取当前 Mod 窗口在桌面中的实际位置与尺寸，单位为桌面像素。<br>`windowId` — 要查询的窗口 ID。 | 请求命令。成功的 host_result.Data 包含 id、title、visible、x、y、width 和 height。 |
| `WorkshopCommand SetGeometry(string requestId, string windowId, int? x = null, int? y = null, int? width = null, int? height = null)` | 移动或调整窗口大小。宿主按可用显示区域和缩放后的最小尺寸约束实际结果。<br>`windowId` — 要调整的窗口 ID。<br>`x` — 桌面横坐标，绝对值最多 100000。null 保留现值。<br>`y` — 桌面纵坐标，绝对值最多 100000。null 保留现值。<br>`width` — 窗口宽度，单位为桌面像素，取值 1–100000。null 保留现值。<br>`height` — 窗口高度，单位为桌面像素，取值 1–100000。null 保留现值。 | 请求命令。成功的 host_result.Data 包含受约束后的窗口快照，几何字段为实际值。 |

### `WorkshopWindowExtensions`

在官方背包、商店、设置或工坊窗口内添加当前 Mod 的扩展页。 [源码](sdk/WorkshopWindowExtensions.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string extensionId, WorkshopWindowTarget target, string title, string text = "", IReadOnlyList<WorkshopExtensionAction>? actions = null, IReadOnlyList<WorkshopExtensionInput>? inputs = null)` | 新增一个官方窗口扩展页，每个 Mod 最多八页。重复 ID 返回 extension_exists。<br>`extensionId` — 当前 Mod 内唯一的扩展页 ID。<br>`target` — 承载扩展页的官方功能窗口。<br>`title` — 扩展页标题，必填，最多 96 个字符。<br>`text` — 正文，最多 1024 个字符，默认为空。<br>`actions` — 最多六个动作按钮，null 表示没有动作。<br>`inputs` — 最多四个文本输入框，null 表示没有输入框。输入框与按钮的 ID 须互相唯一。 | 请求命令。成功的 host_result.Data 包含 id 和 feature_id。 |
| `WorkshopCommand Update(string requestId, string extensionId, WorkshopWindowTarget? target = null, string? title = null, string? text = null, IReadOnlyList<WorkshopExtensionAction>? actions = null, IReadOnlyList<WorkshopExtensionInput>? inputs = null)` | 更新已有扩展页的指定字段。空动作或输入列表可清除对应控件。<br>`extensionId` — 要更新的扩展页 ID。<br>`target` — 新的承载窗口。null 保留现有承载窗口。<br>`title` — 新标题，最多 96 个字符。null 保留现值。<br>`text` — 新正文，最多 1024 个字符。null 保留现值。<br>`actions` — 新按钮列表，最多六项。null 保留现有按钮。<br>`inputs` — 新输入框列表，最多四项。null 保留现有输入框。 | 请求命令。成功的 host_result.Data 包含 id 和更新后的 feature_id。 |
| `WorkshopCommand Remove(string requestId, string extensionId)` | 移除当前 Mod 的扩展页，正在显示时恢复官方内容。<br>`extensionId` — 要移除的扩展页 ID。 | 请求命令。成功的 host_result.Data 包含 id。 |
| `WorkshopCommand List(string requestId)` | 列出当前 Mod 已注册的官方窗口扩展页。 | 请求命令。成功的 host_result.Data.extensions 包含 id、feature_id 和 title。 |
| `WorkshopCommand Open(string requestId, string extensionId)` | 打开承载窗口并显示指定扩展页，宿主不可打开窗口时返回 window_unavailable。<br>`extensionId` — 要打开的扩展页 ID。 | 请求命令。成功的 host_result.Data 包含 id 和 feature_id。 |
| `WorkshopCommand Close(string requestId, string extensionId)` | 退出扩展页并显示原官方页面，承载窗口保持打开。<br>`extensionId` — 要退出的扩展页 ID。 | 请求命令。成功的 host_result.Data 包含 id。 |

<a id="settings-and-design"></a>

## 设置和设计页

### `WorkshopSettings`

声明和持久保存当前 Mod 自己的布尔、整数或文本设置。需要 host 能力。 [源码](sdk/WorkshopSettings.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, string label, bool defaultValue)` | 注册当前 Mod 的布尔设置；已有保存值会保留，首次读取使用默认值。<br>`id` — 设置 ID，使用字母或下划线开头的字母、数字、下划线或短横线。<br>`label` — 显示名称，非空且最多 96 个字符。<br>`defaultValue` — 默认值，true 或 false。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和 value。 |
| `WorkshopCommand Register(string requestId, string id, string label, int defaultValue)` | 注册当前 Mod 的整数设置；已有保存值会保留，首次读取使用默认值。<br>`id` — 设置 ID，使用字母或下划线开头的字母、数字、下划线或短横线。<br>`label` — 显示名称，非空且最多 96 个字符。<br>`defaultValue` — 默认值，-2147483647 至 2147483647。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和 value。 |
| `WorkshopCommand Register(string requestId, string id, string label, string defaultValue)` | 注册当前 Mod 的文本设置；已有保存值会保留，首次读取使用默认值。<br>`id` — 设置 ID，使用字母或下划线开头的字母、数字、下划线或短横线。<br>`label` — 显示名称，非空且最多 96 个字符。<br>`defaultValue` — 默认值，JSON 编码最多 256 个 UTF-8 字节。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和 value。 |
| `WorkshopCommand List(string requestId, int offset = 0)` | 分页列出当前 Mod 已注册的设置及保存值。<br>`offset` — 从零开始的偏移，范围 0–16，默认为零；每页最多八项。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 settings、total、next_offset，末页偏移为 -1。 |
| `WorkshopCommand Get(string requestId, string id)` | 读取当前 Mod 某个已注册设置的当前值和默认值。<br>`id` — 通过 Register 注册的设置 ID。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和 value。 |
| `WorkshopCommand Set(string requestId, string id, bool value)` | 保存当前 Mod 已注册的布尔设置，刷新引用此设置的表单。<br>`id` — 已注册且类型与 value 相符的设置 ID。<br>`value` — 要保存的值，true 或 false。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和保存后的 value。 |
| `WorkshopCommand Set(string requestId, string id, int value)` | 保存当前 Mod 已注册的整数设置，刷新引用此设置的表单。<br>`id` — 已注册且类型与 value 相符的设置 ID。<br>`value` — 要保存的值，-2147483647 至 2147483647。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和保存后的 value。 |
| `WorkshopCommand Set(string requestId, string id, string value)` | 保存当前 Mod 已注册的文本设置，刷新引用此设置的表单。<br>`id` — 已注册且类型与 value 相符的设置 ID。<br>`value` — 要保存的值，JSON 编码最多 256 个 UTF-8 字节。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和保存后的 value。 |
| `WorkshopCommand Reset(string requestId, string id)` | 删除当前 Mod 某项设置的保存值，使其恢复注册的默认值。<br>`id` — 已通过 Register 注册的设置 ID。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和恢复后的 value。 |

### `WorkshopSettingsUi`

向官方设置窗口添加持久设置表单、自定义页面，更新控件或覆盖官方控件。需要 host 能力。 [源码](sdk/WorkshopSettingsUi.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Targets(string requestId, string surface = Settings, string? page = null, int offset = 0)` | 查询可扩展的官方页面、控件和可读写设置，取得各目标 ID 和支持能力。<br>`surface` — 注册表面，使用 Settings 或 Design；默认 Settings。<br>`page` — 可选的官方页面 ID，用于筛选控件和设置；null 时不筛选。<br>`offset` — 从零开始的分页偏移，每页最多八个控件和八项设置；默认零。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 pages、controls、settings、各自总数和 next_offset，末页为 -1。 |
| `WorkshopCommand RegisterPage(string requestId, string id, string title, WorkshopSettingsControl tree, string surface = Settings, string placement = Page, string target = "", IReadOnlyList<string>? settingIds = null, IReadOnlyList<string>? hostSettingIds = null)` | 注册强类型控件树页面，或将它追加到、替换到官方设置页。<br>`id` — 当前 Mod 内唯一的页面注册 ID；相同 ID 重新注册会替换已有定义。<br>`title` — 页面名称，非空且最多 96 个字符。<br>`tree` — 页面根控件；全部节点的 ID 必须唯一，最多 100 节点和八层。<br>`surface` — 注册表面，使用 Settings 或 Design；默认 Settings。<br>`placement` — Page 添加页面，Section 追加区块，Replace 重绘官方页面；默认 Page。<br>`target` — Section 或 Replace 的官方目标页面 ID，来自 Targets；Page 时须为空。<br>`settingIds` — 通过 WorkshopSettings.Register 声明的 Mod 设置 ID，最多 16 项且不可重复；null 时省略。<br>`hostSettingIds` — 来自 Targets 的官方设置 ID，最多 16 项且不可重复；null 时省略。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、surface 和新 generation。 |
| `WorkshopCommand RegisterForm(string requestId, string id, string title, IReadOnlyList<string>? settingIds = null, IReadOnlyList<string>? hostSettingIds = null, string surface = Settings, string placement = Page, string target = "")` | 创建由宿主绘制的持久设置表单；至少提供一项 Mod 设置或官方设置。<br>`id` — 当前 Mod 内唯一的页面注册 ID；相同 ID 重新注册会替换已有定义。<br>`title` — 页面名称，非空且最多 96 个字符。<br>`settingIds` — 通过 WorkshopSettings.Register 声明的 Mod 设置 ID，最多 16 项且不可重复；null 时省略。<br>`hostSettingIds` — 来自 Targets 的官方设置 ID，最多 16 项且不可重复；null 时省略。<br>`surface` — 注册表面，使用 Settings 或 Design；默认 Settings。<br>`placement` — Page 添加页面，Section 追加区块，Replace 重绘官方页面；默认 Page。<br>`target` — Section 或 Replace 的官方目标页面 ID，来自 Targets；Page 时须为空。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、surface 和新 generation。 |
| `WorkshopCommand UpdateControl(string requestId, string id, string controlId, WorkshopSettingsControlChanges changes)` | 局部更新已有控件的内容、图片或画布，保留输入草稿和焦点。<br>`id` — 本 Mod 已注册的页面 ID。<br>`controlId` — 该页面控件树中的目标节点 ID。<br>`changes` — 要更新的显示字段，至少填写一项；null 字段保留原值。改结构或尺寸时重新 RegisterPage。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、surface 和新 generation。 |
| `WorkshopCommand Override(string requestId, string id, string target, WorkshopSettingsControlOverride spec, string surface = Settings)` | 覆盖官方控件的外观、显隐或允许接管的按钮动作，停用 Mod 后恢复。<br>`id` — 当前 Mod 的覆盖注册 ID。<br>`target` — Targets 返回的官方控件 ID。<br>`spec` — 至少填写一项受目标支持的覆盖字段；ActionId 仅供 interceptable 为 true 的按钮。<br>`surface` — 注册表面，使用 Settings 或 Design；默认 Settings。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、surface 和新 generation。 |
| `WorkshopCommand Open(string requestId, string id)` | 打开官方设置窗口并选中当前 Mod 已注册的页面。<br>`id` — 通过 RegisterPage 或 RegisterForm 注册的页面 ID。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、surface、placement。 |
| `WorkshopCommand GetOfficialSetting(string requestId, string id, string surface = Settings)` | 读取正式玩家的一项官方设置及其类型和有效范围。<br>`id` — Targets 返回的官方设置 ID。<br>`surface` — 注册表面，使用 Settings 或 Design；默认 Settings。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、page、label、type、value，以及适用的 min、max 或 options。 |
| `WorkshopCommand SetOfficialSetting(string requestId, string id, bool value, string surface = Settings)` | 通过官方应用和保存事务修改正式玩家的一项设置。<br>`id` — Targets 返回的官方设置 ID，值类型必须匹配其定义。<br>`value` — 布尔开关值。<br>`surface` — 注册表面，使用 Settings 或 Design；默认 Settings。 | 应从 OnEvent 返回的命令；host_result 成功数据返回应用并保存后的官方设置快照，包含 value 和其类型、约束。 |
| `WorkshopCommand SetOfficialSetting(string requestId, string id, int value, string surface = Settings)` | 通过官方应用和保存事务修改正式玩家的一项设置。<br>`id` — Targets 返回的官方设置 ID，值类型必须匹配其定义。<br>`value` — 整数值，须符合 Targets 返回的 min 和 max。<br>`surface` — 注册表面，使用 Settings 或 Design；默认 Settings。 | 应从 OnEvent 返回的命令；host_result 成功数据返回应用并保存后的官方设置快照，包含 value 和其类型、约束。 |
| `WorkshopCommand SetOfficialSetting(string requestId, string id, double value, string surface = Settings)` | 通过官方应用和保存事务修改正式玩家的一项设置。<br>`id` — Targets 返回的官方设置 ID，值类型必须匹配其定义。<br>`value` — 数值选项，例如 interface_scale；须精确匹配 Targets 返回的 options。<br>`surface` — 注册表面，使用 Settings 或 Design；默认 Settings。 | 应从 OnEvent 返回的命令；host_result 成功数据返回应用并保存后的官方设置快照，包含 value 和其类型、约束。 |
| `WorkshopCommand SetOfficialSetting(string requestId, string id, string value, string surface = Settings)` | 通过官方应用和保存事务修改正式玩家的一项设置。<br>`id` — Targets 返回的官方设置 ID，值类型必须匹配其定义。<br>`value` — 文本选项，例如 locale 或 voice_language；须匹配 Targets 返回的 options。<br>`surface` — 注册表面，使用 Settings 或 Design；默认 Settings。 | 应从 OnEvent 返回的命令；host_result 成功数据返回应用并保存后的官方设置快照，包含 value 和其类型、约束。 |
| `WorkshopCommand Remove(string requestId, string id)` | 移除当前 Mod 的页面或官方控件覆盖，并恢复受影响的官方展示。<br>`id` — 要移除的页面或覆盖注册 ID。 | 应从 OnEvent 返回的命令；host_result 成功数据包含被移除的 id。 |
| `WorkshopCommand List(string requestId, int offset = 0)` | 分页列出当前 Mod 的设置 UI 注册项。<br>`offset` — 从零开始的偏移，范围 0–16，默认零；每页最多八项。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 entries、total、next_offset，末页为 -1。 |
| `WorkshopCommand RegisterSetting(string requestId, string id, string label, bool value)` | 注册当前 Mod 的布尔持久设置，供 RegisterForm 或页面 settingIds 引用。<br>`id` — 设置 ID，归当前 Mod 所有。<br>`label` — 设置名称，非空且最多 96 个字符。<br>`value` — 默认值；保存过的值在注册后继续使用。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和 value。 |
| `WorkshopCommand RegisterSetting(string requestId, string id, string label, int value)` | 注册当前 Mod 的整数持久设置，供 RegisterForm 或页面 settingIds 引用。<br>`id` — 设置 ID，归当前 Mod 所有。<br>`label` — 设置名称，非空且最多 96 个字符。<br>`value` — 默认值；保存过的值在注册后继续使用。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和 value。 |
| `WorkshopCommand RegisterSetting(string requestId, string id, string label, string value)` | 注册当前 Mod 的文本持久设置，供 RegisterForm 或页面 settingIds 引用。<br>`id` — 设置 ID，归当前 Mod 所有。<br>`label` — 设置名称，非空且最多 96 个字符。<br>`value` — 默认值；保存过的值在注册后继续使用。 | 应从 OnEvent 返回的命令；host_result 成功数据包含 id、label、type、default 和 value。 |

<a id="desktop-pets"></a>

## 桌宠与桌面界面

### `WorkshopPets`

注册、启用和播放当前 Mod 提供的动画桌宠。 [源码](sdk/WorkshopPets.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, string name, WorkshopPetAnimation idle, IReadOnlyList<WorkshopPetAction>? actions = null)` | 注册或更新一个动画桌宠及其待机和动作动画。<br>`id` — 当前 Mod 命名空间中的桌宠 ID。<br>`name` — 展示名称，非空且最多 96 个字符。<br>`idle` — 循环待机动画，包含图片资源 ID 和逐帧毫秒时长。<br>`actions` — 最多八个动作，动作 ID 在该桌宠内唯一。省略时注册空动作集合。 | 请求命令。host_result 成功数据包含 id、name、idle_frame_count 和动作 ID 数组 actions。 |
| `WorkshopCommand List(string requestId)` | 读取当前 Mod 注册的全部桌宠摘要。 | 请求命令。成功数据包含按 ID 排序的 pets 数组。 |
| `WorkshopCommand Activate(string requestId, string id)` | 切换到当前 Mod 的一个已注册桌宠并播放其待机动画。<br>`id` — 本 Mod 已注册的桌宠 ID。 | 请求命令。成功数据包含 id、name、idle_frame_count 和动作 ID 数组 actions。 |
| `WorkshopCommand Play(string requestId, string id, string actionId)` | 让当前已启用的 Mod 桌宠播放一个已注册动作。<br>`id` — 当前已启用且属于本 Mod 的桌宠 ID。<br>`actionId` — 该桌宠的已注册动作 ID。 | 请求命令。成功数据包含 id 和 action_id，未启用时返回 pet_not_active。 |
| `WorkshopCommand Restore(string requestId)` | 撤销当前 Mod 的角色接管，恢复宿主原本选中的角色。 | 请求命令。成功数据包含 restored=true。 |
| `WorkshopCommand Unregister(string requestId, string id)` | 移除一个已注册桌宠，并在它处于启用状态时恢复原角色。<br>`id` — 本 Mod 已注册的桌宠 ID。 | 请求命令。成功数据包含移除的 id。 |

### `WorkshopPetUi`

为宿主桌宠添加控件或自定义外观。 [源码](sdk/WorkshopPetUi.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Register(string requestId, string id, WorkshopPetButton spec)` | 添加或更新一个桌宠快捷按钮。<br>`id` — 本 Mod 在该界面区域中的注册 ID，相同 ID 再次注册会更新已有内容。<br>`spec` — 按钮标签、动作 ID、提示、图标和启用状态。 | 请求命令。host_result 成功数据包含 surface、id 和新的 generation。 |
| `WorkshopCommand Register(string requestId, string id, WorkshopPetButtonStyle spec)` | 修改一个普通官方快捷按钮的外观。<br>`id` — 本 Mod 在该界面区域中的注册 ID，相同 ID 再次注册会更新已有内容。<br>`spec` — 官方目标按钮、提示和图标；至少设置提示或图标。 | 请求命令。host_result 成功数据包含 surface、id 和新的 generation。 |
| `WorkshopCommand Register(string requestId, string id, WorkshopPetStatusRow spec)` | 向桌宠状态面板添加或更新一条状态行。<br>`id` — 本 Mod 在该界面区域中的注册 ID，相同 ID 再次注册会更新已有内容。<br>`spec` — 状态标签、显示值、图标和强调色。 | 请求命令。host_result 成功数据包含 surface、id 和新的 generation。 |
| `WorkshopCommand Register(string requestId, string id, WorkshopPetNameplate spec)` | 添加或更新桌宠头顶名牌的内容和样式。<br>`id` — 本 Mod 在该界面区域中的注册 ID，相同 ID 再次注册会更新已有内容。<br>`spec` — 副标题、图片和配色；自定义称号需指定本 Mod 的角色 ID。 | 请求命令。host_result 成功数据包含 surface、id 和新的 generation。 |
| `WorkshopCommand RegisterQuickButton(string requestId, string id, WorkshopPetButton spec)` | 在桌宠旁添加或更新作者快捷按钮，点击后向 Mod 发送 pet_ui_action。<br>`id` — 当前 Mod 的快捷按钮 ID，相同 ID 再次注册会更新已有按钮。<br>`spec` — 按钮标签、动作 ID、提示、图标和启用状态。 | 请求命令。host_result 成功数据包含 surface、id 和新的 generation。 |
| `WorkshopCommand OverrideOfficialButton(string requestId, string id, WorkshopPetButtonStyle spec)` | 覆盖普通官方快捷按钮的提示或图标，点击时继续执行官方动作。<br>`id` — 当前 Mod 的按钮外观注册 ID，使用 RemoveQuickButton 撤销。<br>`spec` — 官方按钮目标和外观，提示和图标至少指定一项。 | 请求命令。host_result 成功数据包含 surface、id 和新的 generation。 |
| `WorkshopCommand RegisterStatusRow(string requestId, string id, WorkshopPetStatusRow spec)` | 向桌宠状态面板添加或更新一条只读状态行。<br>`id` — 当前 Mod 的状态行 ID，相同 ID 再次注册会更新已有状态行。<br>`spec` — 状态标签、显示值，以及可选图标和强调色。 | 请求命令。host_result 成功数据包含 surface、id 和新的 generation。 |
| `WorkshopCommand RegisterNameplate(string requestId, string id, WorkshopPetNameplate spec)` | 添加或更新桌宠悬停名牌的副标题、Logo、底图、配色或自定义角色称号。<br>`id` — 当前 Mod 的名牌注册 ID，相同 ID 再次注册会更新已有名牌。<br>`spec` — 名牌内容，至少指定一项文字、图片或配色，自定义称号需同时指定本 Mod 的角色 ID。 | 请求命令。host_result 成功数据包含 surface、id 和新的 generation。 |
| `WorkshopCommand RemoveQuickButton(string requestId, string id)` | 移除作者快捷按钮，或撤销普通官方按钮的外观覆盖。<br>`id` — 当前 Mod 的快捷按钮或官方按钮外观注册 ID。 | 请求命令。host_result 成功数据包含 surface 和 id。 |
| `WorkshopCommand RemoveStatusRow(string requestId, string id)` | 从桌宠状态面板移除作者状态行。<br>`id` — 当前 Mod 的状态行注册 ID。 | 请求命令。host_result 成功数据包含 surface 和 id。 |
| `WorkshopCommand RemoveNameplate(string requestId, string id)` | 撤销当前 Mod 的名牌注册并恢复宿主选定的名牌。<br>`id` — 当前 Mod 的名牌注册 ID。 | 请求命令。host_result 成功数据包含 surface 和 id。 |
| `WorkshopCommand Unregister(string requestId, string surface, string id)` | 移除指定的桌宠界面注册项并恢复宿主展示。<br>`surface` — 界面区域，使用 QuickButton、StatusRow 或 Nameplate 常量。<br>`id` — 本 Mod 在该区域中的注册 ID。 | 请求命令。成功数据包含 surface 和 id。 |
| `WorkshopCommand List(string requestId, int offset = 0)` | 分页读取当前 Mod 的桌宠界面注册项。<br>`offset` — 起始偏移，范围 0–16，默认 0；继续分页使用上次返回的 next_offset。 | 请求命令。成功数据包含 entries、total 和 next_offset，末页为 -1，每页最多八项。 |
| `WorkshopCommand Snapshot(string requestId)` | 读取正式玩家余额、豪格和在线奖励倒计时。 | 请求命令。成功数据包含 current_haoyi、dollars_tenths、rank、rank_title 和 reward_countdown，刀乐单位为十分之一。 |

<a id="practice-tables"></a>

## 本地练习牌桌

### `WorkshopGames`

创建和操作当前 Mod 的本地练习牌桌。筹码只属于练习牌桌。 [源码](sdk/WorkshopGames.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Catalog(string requestId)` | 查询可用游戏、二十一点规则选项和牌桌数量上限。 | 请求命令。host_result 成功数据包含 games、rules 和 max_tables。 |
| `WorkshopCommand StartBlackjack(string requestId, string tableId = "main", int seed = 0, int stake = 100, int balance = 1000, WorkshopBlackjackOptions? rules = null)` | 创建二十一点练习桌并开始首局。<br>`tableId` — 当前 Mod 的牌桌 ID，1–48 个小写字母、数字、下划线或连字符，默认 main。<br>`seed` — 固定随机种子，0–2147483647，默认 0。<br>`stake` — 每局基础下注筹码，1–1000000，默认 100。<br>`balance` — 初始练习筹码，0–1000000000，须足以支付首局下注，默认 1000。<br>`rules` — 二十一点规则，省略时使用标准规则。 | 请求命令。成功数据包含 table_id、game 和 state，后续修改使用 state.sequence。 |
| `WorkshopCommand StartBaccarat(string requestId, string tableId = "main", int seed = 0, int stake = 100, int balance = 1000)` | 创建百家乐练习桌，进入首局下注阶段。<br>`tableId` — 当前 Mod 的牌桌 ID，1–48 个小写字母、数字、下划线或连字符，默认 main。<br>`seed` — 固定随机种子，0–2147483647，默认 0。<br>`stake` — 基础下注筹码，1–1000000，默认 100。<br>`balance` — 初始练习筹码，0–1000000000，默认 1000。 | 请求命令。成功数据包含 table_id、game 和 state。 |
| `WorkshopCommand StartLandlord(string requestId, string tableId = "main", int seed = 0, int stake = 100, int balance = 1000)` | 创建斗地主练习桌并开始首局。<br>`tableId` — 当前 Mod 的牌桌 ID，1–48 个小写字母、数字、下划线或连字符，默认 main。<br>`seed` — 固定随机种子，0–2147483647，默认 0。<br>`stake` — 基础下注筹码，1–1000000，默认 100。<br>`balance` — 初始练习筹码，0–1000000000，默认 1000。 | 请求命令。成功数据包含 table_id、game 和 state。 |
| `WorkshopCommand Snapshot(string requestId, string tableId = "main")` | 读取已有练习牌桌的当前状态和动作序号。<br>`tableId` — 本 Mod 已创建的牌桌 ID，默认 main。 | 请求命令。成功数据包含 table_id、game、state，历史与合法动作可能按响应预算截短。 |
| `WorkshopCommand Hint(string requestId, string tableId = "main")` | 获取引擎对当前练习牌局的操作建议。<br>`tableId` — 本 Mod 已创建的牌桌 ID，默认 main。 | 请求命令。成功数据包含 table_id 和 hint。 |
| `WorkshopCommand NextRound(string requestId, int expectedSequence, string tableId = "main", int seed = 0)` | 在当前局结束后开始下一局，沿用牌桌和规则。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`tableId` — 本 Mod 已创建的牌桌 ID，默认 main。<br>`seed` — 下一局随机种子，0–2147483647，默认 0。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand Reset(string requestId, int expectedSequence, string tableId = "main")` | 重置指定练习牌桌的练习筹码。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`tableId` — 本 Mod 已创建的牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand Close(string requestId, string tableId = "main")` | 关闭指定练习牌桌并释放其名额。<br>`tableId` — 本 Mod 已创建的牌桌 ID，默认 main。 | 请求命令。成功数据包含 table_id 和 closed=true。 |
| `WorkshopCommand Hit(string requestId, int expectedSequence, string tableId = "main")` | 让当前二十一点手牌要一张牌。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`tableId` — 二十一点牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand Stand(string requestId, int expectedSequence, string tableId = "main")` | 让当前二十一点手牌停牌。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`tableId` — 二十一点牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand Double(string requestId, int expectedSequence, string tableId = "main")` | 在规则及筹码允许时让二十一点手牌加倍。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`tableId` — 二十一点牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand Split(string requestId, int expectedSequence, string tableId = "main")` | 在规则及手牌允许时拆分二十一点手牌。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`tableId` — 二十一点牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand BetBaccarat(string requestId, int expectedSequence, IReadOnlyList<WorkshopBaccaratBet> bets, string tableId = "main")` | 在百家乐下注阶段提交一至三项下注。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`bets` — 一至三项下注，每项使用明确的下注区域和筹码数。<br>`tableId` — 百家乐牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand DealBaccarat(string requestId, int expectedSequence, string tableId = "main")` | 让百家乐牌桌发牌并结算已提交的下注。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`tableId` — 百家乐牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand BidLandlord(string requestId, int expectedSequence, int score, string tableId = "main")` | 在斗地主叫分阶段叫分或以零分不叫。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`score` — 叫分，范围 0–3。<br>`tableId` — 斗地主牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand PassLandlord(string requestId, int expectedSequence, string tableId = "main")` | 在斗地主轮到自己时选择不出牌。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`tableId` — 斗地主牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |
| `WorkshopCommand PlayLandlordCards(string requestId, int expectedSequence, IReadOnlyList<WorkshopPlayingCard> cards, string tableId = "main")` | 从斗地主手牌中打出指定的一组牌。<br>`expectedSequence` — 最近状态中的 state.sequence，过期时返回 stale_sequence。<br>`cards` — 最多二十张牌，须与当前手牌中的点数和花色匹配并组成合法牌型。<br>`tableId` — 斗地主牌桌 ID，默认 main。 | 请求命令。成功数据包含更新后的 table_id、game 和 state。 |

<a id="mode-and-canvas"></a>

## 玩法页面、输入与画布

### `WorkshopMode`

创建玩法页面的显示命令。把命令从游戏模式的 OnEvent 返回，由宿主在当前批次应用。 [源码](sdk/WorkshopMode.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand ShowPage(string pageId, string title)` | 打开一页并清空上一页的正文、控件、画布和对话。必须放在返回批次的第一项。<br>`pageId` — 页面稳定 ID，遵循 Mod 内容键格式，最多 64 字符。<br>`title` — 非空单行标题，最多 96 个字符。 | mode_page 命令，应用后后续事件携带当前 page_id。 |
| `WorkshopCommand SetTitle(string title)` | 设置当前玩法窗口标题。<br>`title` — 标题文字，UTF-8 编码最多 1024 字节。 | mode_title 显示命令。 |
| `WorkshopCommand SetText(string text)` | 替换当前玩法正文。<br>`text` — 正文文字，UTF-8 编码最多 1024 字节。 | mode_text 显示命令。 |
| `WorkshopCommand AddChoice(string choiceId, string label)` | 添加一个选项按钮。同批选项会替换当前选项列表，最多八个。<br>`choiceId` — 按钮稳定 ID。同批选项 ID 须唯一。<br>`label` — 按钮文字，UTF-8 编码最多 1024 字节。 | mode_choice 命令。点击后触发 mode_select，字段 choice_id 为指定 ID。 |
| `WorkshopCommand AddInput(string inputId, string label)` | 添加一个文本输入框。须声明 input 能力，同批最多六个。<br>`inputId` — 输入框稳定 ID。同批输入框 ID 须唯一。<br>`label` — 输入框标签，UTF-8 编码最多 1024 字节。 | mode_input 命令。提交后触发 mode_submit，包含 input_id 和 text。 |
| `WorkshopCommand End(string text)` | 结束当前玩法并显示终局文字。宿主同时撤销异步工作、计时器和归属该玩法的 UI。<br>`text` — 终局文字，UTF-8 编码最多 1024 字节。 | mode_end 命令。 |
| `WorkshopCommand SetProgress(double value, double maximum)` | 显示数值进度。<br>`value` — 当前值，须为有限数，范围为 0 到 maximum。<br>`maximum` — 最大值，须为大于零的有限数。 | mode_progress 显示命令。 |
| `WorkshopCommand SetImage(string assetId)` | 显示作者在 Assets 中声明的内嵌图片。须声明 images 能力。<br>`assetId` — 当前 Mod 已声明的图片资源 ID。 | mode_image 命令。同批最多显示一张主图片。 |
| `WorkshopCommand SetScore(int score)` | 设置当前玩法显示的整数分数。<br>`score` — 分数，范围 -2147483647 到 2147483647。 | score_set 显示命令。 |
| `WorkshopCommand SetTheme(string? textColor = null, string? accentColor = null)` | 设置玩法文字颜色与强调色。须声明 theme 能力。省略的颜色保留宿主默认表现。<br>`textColor` — 文字颜色，格式 #RRGGBB 或 #RRGGBBAA，省略时不指定。<br>`accentColor` — 强调色，格式 #RRGGBB 或 #RRGGBBAA，省略时不指定。 | mode_theme 命令。 |
| `WorkshopCommand Say(string text)` | 请求桌宠显示气泡文字。须声明 bubble 能力。<br>`text` — 气泡文字，UTF-8 编码最多 8192 字节。 | bubble_say 命令。 |

### `WorkshopCanvas`

通用玩法页的画布为 640 × 240。向 `WorkshopCanvasWindows.Draw` 提交图元时，以布局回执的实际内容区大小为坐标上限。须声明 canvas 能力，绘制同一 ID 会替换原图元。 [源码](sdk/WorkshopMode.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Clear(string color)` | 清空所有画布图元并设置背景色。<br>`color` — 背景色，格式 #RRGGBB 或 #RRGGBBAA。 | canvas_clear 命令。 |
| `WorkshopCommand DrawRectangle(string id, double x, double y, double width, double height, string color)` | 绘制或更新矩形。<br>`id` — 图元稳定 ID，最多 64 字符。<br>`x` — 左上角横坐标，范围 0–640。<br>`y` — 左上角纵坐标，范围 0–240。<br>`width` — 非负宽度，矩形右边界须不超过 640。<br>`height` — 非负高度，矩形下边界须不超过 240。<br>`color` — 填充颜色，格式 #RRGGBB 或 #RRGGBBAA。 | canvas_rect 命令。所有坐标须为有限数。 |
| `WorkshopCommand DrawText(string id, string text, double x, double y, string color)` | 绘制或更新画布文字。<br>`id` — 图元稳定 ID，最多 64 字符。<br>`text` — 显示文字。连同图元参数序列化后的 UTF-8 命令最多 1024 字节。<br>`x` — 文字横坐标，范围 0–640，须为有限数。<br>`y` — 文字纵坐标，范围 0–240，须为有限数。<br>`color` — 文字颜色，格式 #RRGGBB 或 #RRGGBBAA。 | canvas_text 命令。 |
| `WorkshopCommand DrawImage(string id, string assetId, double x, double y, double width, double height)` | 在画布绘制或更新内嵌图片。须同时声明 images 能力，最多八张。<br>`id` — 图元稳定 ID，最多 64 字符。<br>`assetId` — 当前 Mod 已声明的图片资源 ID。<br>`x` — 左上角横坐标，范围 0–640。<br>`y` — 左上角纵坐标，范围 0–240。<br>`width` — 正数宽度，图片右边界须不超过 640。<br>`height` — 正数高度，图片下边界须不超过 240。 | canvas_image 命令。所有坐标须为有限数。 |

<a id="mode-services"></a>

## 计时、存档、音频与对话命令

### `WorkshopTimers`

创建玩法计时命令。须声明 timers 能力，并订阅对应 timer 或 tick 事件。 [源码](sdk/WorkshopModeServices.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Start(string timerId, double seconds)` | 设置或重置一个一次性计时器。当前会话最多八个计时器。<br>`timerId` — 计时器稳定 ID。到期事件字段 timer_id 使用此 ID。<br>`seconds` — 等待秒数，范围 0.05–3600，须为有限数。 | timer_set 命令。到期触发 timer 后自动移除。 |
| `WorkshopCommand Cancel(string timerId)` | 取消指定的一次性计时器。<br>`timerId` — 此前创建的计时器 ID。 | timer_cancel 命令。 |
| `WorkshopCommand StartTicks(int frequencyHz)` | 开启当前玩法的周期 tick 事件。<br>`frequencyHz` — 每秒目标次数，范围 1–15。宿主按真实帧推进，事件带 delta 和 elapsed 秒数。 | tick_start 命令。 |
| `WorkshopCommand StopTicks()` | 停止周期 tick 事件。 | tick_stop 命令。 |

### `WorkshopStorage`

保存当前玩法所属 Mod 的字符串数据。须声明 storage 能力，下次事件从 WorkshopEvent.Saved 读取。 [源码](sdk/WorkshopModeServices.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Set(string key, string value)` | 写入或替换一个持久字符串。同一 Mod 最多保存 32 个键。<br>`key` — 存档键，遵循稳定内容键格式，最多 64 字符。<br>`value` — 保存值，UTF-8 编码最多 1024 字节。 | save_set 命令。宿主在成功应用当前批次后写入独立 Mod 存档。 |
| `WorkshopCommand Delete(string key)` | 删除一个已保存的键。<br>`key` — 要删除的存档键。 | save_delete 命令。 |

### `WorkshopAudio`

播放玩法内嵌音频。须声明 audio 能力。 [源码](sdk/WorkshopModeServices.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Play(string assetId)` | 播放在当前 Mod 的 Assets 中声明的音频。<br>`assetId` — 已声明的音频资源 ID。同一事件批次最多请求播放一次。 | play_sound 命令，音量与播放可用状态服从宿主偏好。 |

### `WorkshopAi`

调用玩法已有的宿主 AI 连接，并管理玩法对话记录。须声明 ai 能力。 [源码](sdk/WorkshopModeServices.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand AppendMessage(WorkshopChatRole role, string text)` | 追加一条玩法对话记录，界面保留最近 64 条。<br>`role` — 消息角色。<br>`text` — 消息文字，UTF-8 编码最多 8192 字节。 | chat_append 命令。 |
| `WorkshopCommand RequestReply(string requestId, string prompt)` | 请求通过玩家已配置的 AI 连接生成一条回复。当前玩法最多四个待完成请求。<br>`prompt` — 提示文字，UTF-8 编码最多 8192 字节。 | ai_request 命令。结果通过订阅的 ai_result 事件返回。 |
| `WorkshopCommand Cancel(string requestId)` | 取消当前玩法中尚未完成的 AI 请求。 | ai_cancel 命令。 |

### `WorkshopFocusRewards`

非玩法 Mod 在 focus_completed 事件中可返回的专注奖励动作。 [源码](sdk/WorkshopModeServices.cs)

| 方法签名 | 用途和参数 | 执行结果 |
| --- | --- | --- |
| `WorkshopCommand Celebrate()` | 请求宿主在专注完成时播放 celebrate 庆祝动作。 | play_action 命令，仅在非玩法 Mod 的 focus_completed 回调中生效，每批最多一次。 |
| `WorkshopCommand ShowHello()` | 请求宿主在专注完成时显示 hello 对白。 | show_dialogue 命令，仅在非玩法 Mod 的 focus_completed 回调中生效，每批最多一次。 |

<a id="parameter-types"></a>

## 参数类型与枚举

### `WorkshopBaccaratBet`

百家乐一项下注。 [源码](sdk/WorkshopGames.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `WorkshopBaccaratBetKind Kind` | 下注区域。 |
| `int Amount` | 下注筹码数，1–1000000000，须符合牌桌可用筹码。 |

### `WorkshopBaccaratBetKind`

百家乐下注区域。 [源码](sdk/WorkshopGames.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Player` | 闲家。 |
| `Banker` | 庄家。 |
| `Tie` | 和局。 |

### `WorkshopBlackjackOptions`

二十一点练习桌在创建时锁定的规则。 [源码](sdk/WorkshopGames.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `bool DealerHitsSoft17 = false` | 庄家遇软 17 是否继续要牌，默认 false。 |
| `bool AllowDouble = true` | 是否允许加倍，默认 true。 |
| `bool AllowSplit = true` | 是否允许分牌，默认 true。 |
| `int DealerStandTotal = 17` | 庄家停牌点数，范围 12–20，默认 17。 |
| `int NaturalPayoutNumerator = 3` | 天然二十一点赔付比的分子，范围 1–10，默认 3。 |
| `int NaturalPayoutDenominator = 2` | 天然二十一点赔付比的分母，范围 1–10，默认 2。 |
| `int DeckCount = 1` | 牌副数，范围 1–8，默认 1。 |

### `WorkshopChatRole`

玩法对话记录的消息角色。 [源码](sdk/WorkshopModeServices.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `User` | 玩家发出的文字。 |
| `Assistant` | 助手回复。 |
| `System` | 系统消息。 |

### `WorkshopDealerDecisionArguments`

庄家要牌判断的参数。 [源码](sdk/WorkshopMethodPatches.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `int Total` | 总点数，范围 0–40。 |
| `bool Soft` | 是否为软牌。 |
| `int StandTotal` | 停牌点数，范围 12–20。 |
| `bool DealerHitsSoft17` | 是否在软 17 要牌。 |

### `WorkshopDependency`

依赖另一个 Mod，并指定允许的包版本范围。 [源码](sdk/WorkshopMod.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Id` | 被依赖的 Mod ID。 |
| `string MinimumVersion = ""` | 包含此版本。空字符串表示无下界。 |
| `string MaximumVersion = ""` | 排除此版本。空字符串表示无上界。 |
| `bool Optional = false` | 允许依赖缺失。依赖存在时仍需满足版本范围。 |

### `WorkshopEvent`

宿主送给当前 Mod 的事件。 [源码](sdk/WorkshopMod.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Name` | 事件名称，须由插件在 Describe 中声明。 |
| `IReadOnlyDictionary<string, string> Fields` | 该事件携带的只读字段，传输值为字符串。 |
| `IReadOnlyDictionary<string, string> Saved` | 属于当前 Mod 的只读保存状态快照。 |

### `WorkshopExtensionAction`

官方窗口扩展页中的动作按钮。 [源码](sdk/WorkshopWindowExtensions.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Id` | 页内唯一的控件 ID，点击后通过 window_extension_action 的 action_id 返回。 |
| `string Label` | 按钮文字，必填，最多 96 个字符。 |

### `WorkshopExtensionInput`

官方窗口扩展页中的文本输入框，提交时产生 window_extension_submit。 [源码](sdk/WorkshopWindowExtensions.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Id` | 页内唯一的控件 ID，提交时作为 input_id 返回。 |
| `string Label` | 输入框标签，必填，最多 96 个字符。 |
| `string Placeholder = ""` | 空输入时的提示，最多 128 个字符。玩家输入最多 256 个字符和 1024 个 UTF-8 字节。 |

### `WorkshopHandPayoutArguments`

手牌派彩计算的参数。 [源码](sdk/WorkshopMethodPatches.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `WorkshopPayoutOutcome Outcome` | 手牌输赢类型。 |
| `int Wager` | 下注金额，范围 0–1000000000。 |
| `int NaturalNumerator` | 天然二十一点派彩分子，范围 1–10。 |
| `int NaturalDenominator` | 天然二十一点派彩分母，范围 1–10。 |

### `WorkshopHostResult`

游戏执行请求后发回的结果。 [源码](sdk/WorkshopHost.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string RequestId` | 发起请求时的关联 ID。 |
| `string Operation` | 宿主执行的操作名。 |
| `bool Ok` | 请求执行成功时为 true。 |
| `string Error` | 失败时的宿主错误码。 |
| `JsonElement Data` | 该操作的成功结果对象。失败时为空对象。 |

### `WorkshopItemType`

社区物品的用途。物品定义属于当前 Mod。 [源码](sdk/WorkshopEconomy.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Collectible` | 普通收藏品。 |
| `Consumable` | 使用时可获得豪意奖励的消耗品。 |

### `WorkshopMenuActionTarget`

独立菜单动作可挂载的位置。 [源码](sdk/WorkshopMenu.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Private` | 当前 Mod 的独立弹出菜单及其窗口菜单。 |
| `Main` | 桌宠右键菜单首页。 |
| `Play` | 桌宠右键菜单的玩法页。 |

### `WorkshopMenuItem`

菜单动作。提供子项时，此项作为子菜单。 [源码](sdk/WorkshopMenu.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Id` | 整棵树内唯一的节点 ID。叶子项点击后作为 action_id 返回。 |
| `string Label` | 显示文字，最多 128 个 UTF-8 字节。 |
| `bool Enabled = true` | 是否可点击。父节点禁用时其子项也禁用。 |
| `IReadOnlyList<WorkshopMenuItem>? Children = null` | 子菜单节点。null 表示动作项，子菜单须至少包含一项。 |

### `WorkshopMenuTarget`

多级菜单可挂载的桌宠右键菜单分区。 [源码](sdk/WorkshopMenu.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Main` | 右键菜单首页。 |
| `Play` | 玩法。 |
| `Hoho` | HOHO 棋牌。 |
| `Time` | 时间管理。 |
| `Notes` | 便签与记录。 |
| `Life` | 生活。 |
| `Money` | 金钱。 |
| `Sound` | 声音。 |

### `WorkshopPayoutOutcome`

手牌派彩的输赢类型。 [源码](sdk/WorkshopMethodPatches.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Blackjack` | 天然二十一点。 |
| `Win` | 胜利。 |
| `Push` | 平局。 |
| `Lose` | 失败，宿主支持的 lose 值。 |
| `Loss` | 失败，宿主支持的 loss 值。 |

### `WorkshopPetAction`

一段具名桌宠动作动画。 [源码](sdk/WorkshopPets.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Id` | 桌宠内唯一的动作 ID。 |
| `IReadOnlyList<string> Frames` | 一至十六个内嵌图片资源 ID；同一段动画中各帧尺寸必须相同。 |
| `IReadOnlyList<int> DurationsMs` | 与 Frames 等长的毫秒时长，每帧 16–10000 毫秒，整段最多 120000 毫秒。 |

### `WorkshopPetAnimation`

一段循环待机动画。一个 Mod 的全部桌宠共用 16 Mi 解码像素预算。 [源码](sdk/WorkshopPets.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `IReadOnlyList<string> Frames` | 一至十六个内嵌图片资源 ID；同一段动画中各帧尺寸必须相同。 |
| `IReadOnlyList<int> DurationsMs` | 与 Frames 等长的毫秒时长，每帧 16–10000 毫秒，整段最多 120000 毫秒。 |

### `WorkshopPetButton`

作者自己的桌宠快捷按钮，点击向所属 Mod 发送 pet_ui_action。 [源码](sdk/WorkshopPetUi.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Label` | 按钮标签，单行且最多 64 个字符。 |
| `string? ActionId = null` | 点击动作 ID，省略时使用注册条目 ID。 |
| `string? Tooltip = null` | 单行悬停提示，最多 160 个字符，省略时使用 Label。 |
| `string? IconAsset = null` | 内嵌图片资源 ID，省略时使用宿主工坊图标。 |
| `bool Enabled = true` | 按钮是否可点击，默认 true。 |

### `WorkshopPetButtonStyle`

修改已有官方按钮的显示样式，保留其原有点击动作。 [源码](sdk/WorkshopPetUi.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Target` | 官方按钮目标，支持 dialogue、rain、sandevistan、military_sandevistan、wulianghaozhu_domain、fumo_yuhaozi_domain。 |
| `string? Tooltip = null` | 单行悬停提示，最多 160 个字符；与 IconAsset 至少设置一项。 |
| `string? IconAsset = null` | 内嵌图片资源 ID；与 Tooltip 至少设置一项。 |

### `WorkshopPetNameplate`

桌宠悬停名牌内容，至少设置一项文字、图片或配色。 [源码](sdk/WorkshopPetUi.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string? Subtitle = null` | 单行副标题，最多 64 个字符。 |
| `string? Title = null` | 自定义称号，单行且最多 64 个字符，须同时指定 CharacterId。 |
| `string? CharacterId = null` | 仅对同一 Mod 注册并启用的此桌宠显示；省略时应用共享名牌样式。 |
| `string? LogoAsset = null` | 可选 Logo 内嵌图片资源 ID。 |
| `string? BackgroundAsset = null` | 可选名牌底图内嵌图片资源 ID。 |
| `string? Accent = null` | 可选强调色，格式为 #RRGGBB 或 #RRGGBBAA。 |

### `WorkshopPetStatusRow`

桌宠状态面板的一条附加只读状态行。 [源码](sdk/WorkshopPetUi.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Label` | 单行状态标签，最多 64 个字符。 |
| `string Value` | 单行显示值，最多 64 个字符。 |
| `string? IconAsset = null` | 可选内嵌图片资源 ID。 |
| `string? Accent = null` | 可选强调色，格式为 #RRGGBB 或 #RRGGBBAA。 |

### `WorkshopPlayingCard`

斗地主出牌使用的一张牌，点数和花色须与宿主快照一致。 [源码](sdk/WorkshopGames.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `int Rank` | 点数，普通牌 3–15（14 为 A、15 为 2），小王 16、大王 17。 |
| `int Suit` | 普通牌花色编号 0–3，练习牌堆的王使用 4，使用 state 中的原值。 |

### `WorkshopSettingsAlignment`

控件内容的对齐方式。 [源码](sdk/WorkshopSettingsControls.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Start` | 起始边对齐。 |
| `Center` | 居中。 |
| `End` | 末端边对齐。 |

### `WorkshopSettingsControl`

设置页的一个控件。整页最多 100 个节点、八层；可选属性为 null 时省略，由宿主采用默认值。 [源码](sdk/WorkshopSettingsControls.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Id` | 页内唯一的节点 ID，须满足 SDK ID 规则。 |
| `WorkshopSettingsControlType Type` | 控件类型；只填写该类型支持的专属属性。 |
| `IReadOnlyList<WorkshopSettingsControl>? Children` | 容器的子节点，仅 Column、Row、Scroll 支持；Scroll 必须包含一个子节点。 |
| `double? Width` | 设计逻辑宽度，范围 0–2048；Image 和 Canvas 必须大于零。 |
| `double? Height` | 设计逻辑高度，范围 0–2048；Image 和 Canvas 必须大于零。 |
| `bool? Grow` | 是否占用剩余布局空间，省略时为 false。 |
| `WorkshopSettingsAlignment? Align` | Column、Row、Label、Text 的对齐方式，省略时为 Start。 |
| `WorkshopSettingsTone? Tone` | 宿主主题层级，省略时为 Plain。 |
| `bool? Visible` | 是否显示，省略时为 true。 |
| `bool? Enabled` | 是否启用，省略时为 true；禁用的父节点同时禁用其后代。 |
| `bool? NotifyInput` | 是否发送此节点的 settings_ui_input 输入事件，省略时为 false。 |
| `string? Text` | Label、Text 或 Button 的文字，最多 8192 个 UTF-8 字节。 |
| `string? Placeholder` | Input 的输入提示，最多 256 个 UTF-8 字节。 |
| `string? Submit` | Button 提交时关联的 Input 节点 ID；省略或空字符串表示普通动作。 |
| `bool? Follow` | Scroll 是否自动跟随末尾，省略时为 false。 |
| `string? AssetId` | Image 引用的图片 ID，须先通过 WorkshopAsset 声明为 DLL 内嵌资源。 |
| `WorkshopSettingsImageFit? Fit` | Image 的图片缩放方式，省略时为 Contain。 |
| `string? Background` | Canvas 的背景颜色，格式为 #RRGGBB 或 #RRGGBBAA，省略时为 #202632。 |
| `IReadOnlyList<WorkshopSettingsPrimitive>? Primitives` | Canvas 图元，最多 512 项；图元必须位于画布边界内。 |

### `WorkshopSettingsControlChanges`

局部更新已有控件的显示内容。填写适合目标类型的属性，null 属性保留原值；至少填写一项。 [源码](sdk/WorkshopSettingsControls.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `WorkshopSettingsAlignment? Align` | Column、Row、Label、Text 的对齐方式，省略时为 Start。 null 时保留原值。 |
| `WorkshopSettingsTone? Tone` | 宿主主题层级，省略时为 Plain。 null 时保留原值。 |
| `bool? Visible` | 是否显示，省略时为 true。 null 时保留原值。 |
| `bool? Enabled` | 是否启用，省略时为 true；禁用的父节点同时禁用其后代。 null 时保留原值。 |
| `string? Text` | Label、Text 或 Button 的文字，最多 8192 个 UTF-8 字节。 null 时保留原值。 |
| `string? Placeholder` | Input 的输入提示，最多 256 个 UTF-8 字节。 null 时保留原值。 |
| `string? AssetId` | Image 引用的图片 ID，须先通过 WorkshopAsset 声明为 DLL 内嵌资源。 null 时保留原值。 |
| `WorkshopSettingsImageFit? Fit` | Image 的图片缩放方式，省略时为 Contain。 null 时保留原值。 |
| `string? Background` | Canvas 的背景颜色，格式为 #RRGGBB 或 #RRGGBBAA，省略时为 #202632。 null 时保留原值。 |
| `IReadOnlyList<WorkshopSettingsPrimitive>? Primitives` | Canvas 图元，最多 512 项；图元必须位于画布边界内。 null 时保留原值。 |

### `WorkshopSettingsControlOverride`

官方控件的外观和动作覆盖。至少设置一个受目标支持的字段，null 字段省略。 [源码](sdk/WorkshopSettingsUi.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string? Text = null` | 按钮、开关、选择器或标签的文字，最多 160 个字符。 |
| `string? Tooltip = null` | 悬停提示，最多 160 个字符。 |
| `string? IconAsset = null` | 已声明的内嵌图片 ID，适用于支持图标的按钮、开关、选择器或图片控件。 |
| `bool? Visible = null` | 是否显示该官方控件。 |
| `bool? Enabled = null` | 是否启用，适用于按钮、开关、选择器、文本和数字控件。 |
| `string? ActionId = null` | 将允许接管的按钮点击通知为此动作 ID；通过 ActionEvent 接收。目标必须支持 interceptable。 |

### `WorkshopSettingsControlType`

设置页面节点类型。每种类型的专属属性由宿主验证。 [源码](sdk/WorkshopSettingsControls.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Column` | 纵向容器，接受 Children 和 Align。 |
| `Row` | 横向容器，接受 Children 和 Align。 |
| `Scroll` | 滚动容器，Children 必须恰有一个子节点。 |
| `Label` | 单行标签，接受 Text 和 Align。 |
| `Text` | 正文文本，接受 Text 和 Align。 |
| `Input` | 文本输入框，接受 Placeholder。 |
| `Button` | 动作按钮，接受 Text 和 Submit。 |
| `Image` | 内嵌图片，接受 AssetId 和 Fit，宽高须大于零。 |
| `Canvas` | 绘制画布，接受 Background 和 Primitives，宽高须大于零。 |

### `WorkshopSettingsImageFit`

图片在控件区域中的缩放方式。 [源码](sdk/WorkshopSettingsControls.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Contain` | 保持比例并完整显示。 |
| `Cover` | 保持比例并覆盖区域。 |
| `Stretch` | 拉伸到控件宽高。 |

### `WorkshopSettingsPrimitive`

画布中的一个图元。每个图元填写对应 Kind 的全部专属属性，其余专属属性留空。 [源码](sdk/WorkshopSettingsControls.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Id` | 同一画布内唯一的图元 ID。 |
| `WorkshopSettingsPrimitiveKind Kind` | 图元类型，决定所需的专属属性。 |
| `double X` | 横向坐标，采用画布设计逻辑单位；圆形为圆心，其余为起点。 |
| `double Y` | 纵向坐标，采用画布设计逻辑单位；圆形为圆心，其余为起点。 |
| `double? W` | Rect 或 Image 的宽度，须大于零，图元右边缘不能超过画布。 |
| `double? H` | Rect 或 Image 的高度，须大于零，图元下边缘不能超过画布。 |
| `double? Radius` | Circle 的半径，须大于零且整个圆位于画布内。 |
| `string? Text` | Text 的文字，最多 1024 个 UTF-8 字节。 |
| `string? Color` | Rect、Circle、Text 的颜色，格式为 #RRGGBB 或 #RRGGBBAA。 |
| `string? AssetId` | Image 的内嵌图片 ID，来自 WorkshopAsset；图片图元省略 Color。 |

### `WorkshopSettingsPrimitiveKind`

设置画布支持的绘制图元。 [源码](sdk/WorkshopSettingsControls.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Rect` | 矩形，填写 W、H 和 Color。 |
| `Circle` | 圆形，填写 Radius 和 Color。 |
| `Text` | 文本，填写 Text 和 Color。 |
| `Image` | 图片，填写 W、H 和 AssetId。 |

### `WorkshopSettingsTone`

使用宿主主题中的文本或按钮层级。 [源码](sdk/WorkshopSettingsControls.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Plain` | 普通内容。 |
| `Muted` | 弱化内容。 |
| `Accent` | 强调内容。 |
| `Primary` | 主要操作。 |
| `Title` | 标题。 |

### `WorkshopStockSide`

社区股票委托方向。 [源码](sdk/WorkshopEconomy.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Buy` | 使用社区资金买入。 |
| `Sell` | 卖出社区账户中的持仓。 |

### `WorkshopWindowAction`

独立 Mod 窗口中的动作按钮。 [源码](sdk/WorkshopWindows.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `string Id` | 窗口内唯一的动作 ID，点击后通过 window_action 的 action_id 返回。 |
| `string Label` | 按钮文字，最多 128 个 UTF-8 字节。 |

### `WorkshopWindowTarget`

允许添加 Mod 扩展页的官方功能窗口。 [源码](sdk/WorkshopWindowExtensions.cs)

| 字段或枚举值 | 说明 |
| --- | --- |
| `Inventory` | 背包。 |
| `Shop` | 商店。 |
| `Settings` | 设置。 |
| `Workshop` | 创意工坊管理器。 |

<a id="events-and-capabilities"></a>

## 事件和能力

用 `WorkshopEvents` 常量在 `Describe()` 中订阅事件，用 `WorkshopCapabilities` 常量声明相应能力。
每个事件的触发时机和字段在常量的中文提示里。建议从菜单的 `WorkshopEvents.MenuAction`、桌宠按钮的
`WorkshopEvents.PetUiAction` 或设置页的 `WorkshopEvents.SettingsUiAction` 开始。[事件及能力源码](sdk/WorkshopEvents.cs)

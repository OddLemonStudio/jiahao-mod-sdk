# C# 宿主 API 参考

简体中文 · [English](host-api.en.md)

本指南介绍当前本地可信 C# 作者 API。使用 `Jiahao.ModSdk` 编译 Mod，启动游戏时显式选择生成的 DLL，并固定批准该文件的 SHA-256。可信代码以游戏进程权限执行。宿主通过经过校验的请求提供下列操作。

编写新 Mod 时，先查阅 [C# 方法签名和参数](csharp-api.md)。本文记录宿主回调、权限、配额和底层字段。

**SDK 1.6.0 预览版**增加了 [DLC 依赖和授权变更通知](#workshop-dlc)。新功能需要支持它们的游戏版本。只使用旧接口的 Mod 可以保留原来的最低 API 版本。

[API 1.5.0 宿主扩展草案](host-extensions.md)约定独立画布窗口、画面特效实例、桌面动画与领域演出、宿主配置组的操作及事件。

<a id="requests-and-results"></a>

## 请求与结果

在 `Describe()` 中声明 `WorkshopCapabilities.Host` 和 `WorkshopEvents.HostResult`。从 `OnEvent()` 返回具名 C# 方法创建的命令。宿主在后续帧执行排队请求，再发送 `host_result`。
`WorkshopHost.TryReadResult()` 提供 `RequestId`、`Operation`、`Ok`、`Error` 和 `Data`，其中 `Data` 是独立的 `JsonElement` 对象。请求失败时返回错误码和空数据对象。请求记录的属性名使用 snake_case。

```csharp
using System;
using System.Collections.Generic;
using Jiahao.ModSdk;

public sealed class CommunityExample : IWorkshopMod
{
    public WorkshopModDefinition Describe() => new(
        "community_example", "社区示例", "由 Mod 管理的背包", true,
        new[] { WorkshopEvents.ModeStart, WorkshopEvents.ModeSelect, WorkshopEvents.HostResult },
        new[] { WorkshopCapabilities.Host })
    {
        ApiVersion = WorkshopHost.TypedApiVersion
    };

    public IReadOnlyList<WorkshopCommand> OnEvent(WorkshopEvent ev)
    {
        if (ev.Name == WorkshopEvents.ModeStart)
            return new[]
            {
                WorkshopMode.SetTitle("社区示例"),
                WorkshopInventory.Register("register_token", id: "token", name: "社区代币", stackLimit: 99)
            };
        if (WorkshopHost.TryReadResult(ev, out var result))
        {
            if (!result.Ok)
                return new[] { WorkshopMode.SetText(result.Error) };
            if (result.RequestId == "register_token")
                return new[] { WorkshopInventory.List("read_inventory") };
            return new[] { WorkshopMode.SetText(result.Data.GetRawText()) };
        }
        return Array.Empty<WorkshopCommand>();
    }
}
```

请求 ID 长度为 1–64，只能包含 ASCII 字母、数字、`_` 或 `-`，并以字母或 `_` 开头。同一事件批次中的请求 ID 必须唯一。每批最多允许八个宿主请求。请求 JSON 和结果数据各有 8192 字节的 UTF-8 上限。宿主每帧最多处理 16 个排队条目，每个 Mod 每秒最多执行 32 个请求。超出的请求返回 `host_rate_limited`。一个 Mod 的未完成排队请求超过 16 个时，会以 `host_queue_full` 进入故障状态。停止或停用 Mod 时，宿主撤销其排队回调、窗口、菜单、活动和练习牌桌。若模式结束前需要结算事务，应先发送请求并等待对应的 `host_result`，再返回 `mode_end`。

下表直接列出必填键，`key=value` 表示可选键及其默认值。无参数操作传入 `{}`。整数字段接受规定范围内有限且为整数的 JSON 数字。未知操作返回 `unsupported_operation`。各领域校验还可能返回更具体的错误，例如资源不可用、ID 无效或事务失败。

<a id="discovery-inspection-and-settings"></a>

## 能力发现、检查与设置

| 操作 | 参数 | 成功数据 |
| --- | --- | --- |
| `mod.operations` | 空 | `operations`，按名称排序的受支持操作 |
| `mod.validate_request` | `operation` | `operation`、`supported`，检查操作是否可用 |
| `mod.inspect` | 可选 `id`，默认当前 Mod 的 ID | 公开包元数据、`enabled`、`availability`，依赖阻塞时提供失败 `reason` |
| `mod.preview` | `id`、`version="1.0.0"`、`api_version="1.0.0"`、`dependencies=[]`，依赖字段见下文 | 候选 `status`（包含 `status` 和 `error` 字段）、`ordered_ids` 和 `diagnostics`。基于当前选择预检，不加载代码或更改启用状态 |
| `host.environment` | 空 | `api_version`、`locale`、`interface_scale`、`platform` |
| [`dlc.query`](#workshop-dlc) | `app_id`（整数，仅限官方 DLC） | `app_id` 和 `state`（`owned`、`missing` 或 `unknown`） |
| `metrics.snapshot` | 空 | 当前 Mod 的 `requests`、`failures`、`last_duration_us`，统计截至本次请求执行前 |
| `settings.register` | `id`、`label`、`type`、`default` | 设置快照，包含 `id`、`label`、`type`、`default`、`value` |
| `settings.list` | `offset=0` | `settings`（按 ID 排序，最多八项）、`total`、`next_offset`（末页为 `-1`） |
| `settings.get` | `id` | 设置快照 |
| `settings.set` | `id`、`value` | 更新后的设置快照 |
| `settings.reset` | `id` | 恢复默认值后的设置快照 |

设置归属于各自的 Mod。每个运行中的 Mod 最多注册 16 项设置。标签最多 96 个字符，类型为 `bool`、`int` 或 `text`。整数范围为 -2147483647 至 2147483647。文本值的 JSON 编码最多占 256 个 UTF-8 字节。设置值持久保存，定义需在 Mod 加载时重新声明。可用这些操作在自己的页面或窗口里绘制设置控件，也可以通过 `WorkshopSettingsUi` 接入游戏内置设置窗口。

<a id="community-profile-inventory-and-commerce"></a>

## 社区档案、背包与交易

每个 Mod 拥有独立持久化的社区档案、物品目录、持仓和交易历史。社区初始资金为 1000 个十分之一刀乐。以 `_tenths` 结尾的金额使用十分之一刀乐，以 `_cents` 结尾的股价使用美分。显示和计算时应保留这些单位。

物品和商品定义的输入 ID 是本地 ID，长度为 1–64，可包含小写 ASCII 字母、数字、`.`、`_` 或 `-`，并以字母或数字开头。宿主返回带命名空间的 ID，例如 `sdk:community_example:token`。后续请求仍传入原始本地 ID。重复注册同一定义具有幂等性，修改已有物品或商品定义会返回 `definition_conflict`。每个目录最多支持 64 项物品定义和 64 项商品。

资金、背包和工作变更接受可选的 `request_id`。重试同一业务动作时应提供稳定 ID，语法与社区物品和商品的小写 ID 一致。宿主按 Mod、操作和该 ID 划分事务回执。省略或传入空值时，宿主自动生成事务 ID。C# 方法中的 `requestId` 用于关联响应，`transactionId` 用于事务去重。

| 操作 | 参数 | 成功数据 |
| --- | --- | --- |
| `profile.read` | 空 | `dollars_tenths`、`current_haoyi`、`peak_haoyi`、`stock_holdings`、`revision` |
| `profile.history` | `offset=0` | `records`、总数 `count`、`net_tenths`，最多 12 条历史记录 |
| `profile.credit` | `amount_tenths`、可选 `request_id` | 事务结果 |
| `profile.spend` | `amount_tenths`、可选 `request_id` | 事务结果 |
| `inventory.register` | `id`、`name`、`description=""`、`type="collectible"`、`stack_limit=99`、`haoyi_reward=0` | 带命名空间的 `id`、`local_id` |
| `inventory.list` | `offset=0` | `items`、`count`、`offset`、`next_offset` |
| `inventory.grant` | `item_id`、`quantity=1`、可选 `request_id` | 事务结果 |
| `inventory.consume` | `item_id`、`quantity=1`、可选 `request_id` | 库存扣除的事务结果 |
| `inventory.use` | `item_id`、`quantity=1`、可选 `request_id` | 使用消耗品的事务结果，包含社区豪意奖励 |
| `shop.register` | `id`、`item_id`、`price_tenths`、`quantity=1` | 带命名空间的商品 `id`、`local_id` |
| `shop.list` | `offset=0` | `offers`、`count`、`offset`、`next_offset` |
| `shop.purchase` | `offer_id`、`quantity=1`、可选 `request_id` | 事务结果 |
| `work.status` | 空 | `dollars_tenths`、`cooldown_until`、`now_unix`、`available` |
| `work.start` | `stake_tenths`、可选 `request_id` | 社区档案中的正式工作结算结果 |

入账、支出和工作投入金额范围为 1 至 9999999。物品名称最多 96 个字符，描述最多 500 个字符。物品类型为 `collectible` 或 `consumable`。堆叠上限范围为 1 至 999。消耗品要求堆叠上限大于 1。消耗品的 `haoyi_reward` 范围为 0 至 999999。
唯一物品每次只能发放一个，消耗操作要求物品可堆叠。发放、消耗和使用数量范围为 1 至 999，并遵守持有量和堆叠限制。商品价格范围为 0 至 9999999，单份商品的供应数量范围为 1 至 999。购买份数范围为 1 至 99，实际购买数量为份数乘以单份供应数量。

背包条目包含 `item_id`、`display_name`、`description`、`item_type`、`quantity`、`owned` 和 `stack_limit`。其他字段随物品类型变化，包括 `haoyi_reward` 和 `available_action`。商品条目包含 `offer_id`、`item_id`、以十分之一刀乐计的 `price_dollars`、`quantity`、`locked`、`lock_reason`、持有状态和可购买数量。事务结果携带正式结算字段，例如 `success`、`reason` 和 `transaction_id`，以及该操作对应的增减量。失败通过 `WorkshopHostResult.Error` 返回。

背包和商品每页最多 12 项，为满足结果大小限制，实际页长可能更短。使用 `next_offset` 继续读取，直至到达 `count`。历史、背包和商品的偏移量范围为 0 至 1000000。

<a id="historical-market-and-community-trading"></a>

## 历史行情与社区交易

| 操作 | 参数 | 成功数据 |
| --- | --- | --- |
| `stocks.list` | 空 | `stock_ids` |
| `stocks.history` | `stock_id`、`offset=0`、`limit=12` | `candles`、K 线总数 `count`、`dataset_id` |
| `stocks.account` | 空 | 与档案快照相同的社区账户字段 |
| `stocks.quote` | `stock_id`、`quantity=1`、`side="buy"` | 可执行报价结果 |
| `stocks.order` | `stock_id`、`quantity=1`、`side="buy"`、可选 `request_id` | 使用当前报价的事务结果 |

股票 ID 使用目录中的值。历史数据每次读取 1–12 根 K 线，偏移范围为 0 至 `count-1`。K 线包含 `open_cents`、`high_cents`、`low_cents`、`close_cents`、`volume` 和 `timestamp_unix`。
买卖数量范围为 1 至 999999。委托方向使用 `buy` 或 `sell`，并校验社区现金或持仓。下单时获取最新报价，再连同匹配的市场修订号一起提交。报价字段包括 `market_revision`、`quote_revision`、`unit_price_cents`、`base_price_cents`、`impact_bps`、`impact_cents`、`fee_tenths`、`fee_base_tenths`、`notional_cents`、`settlement_tenths`、`quantity`、`dollars_delta` 和 `holding_delta`。

<a id="windows-menus-and-desktop-geometry"></a>

## 窗口、菜单与桌面几何

窗口和菜单 ID 归属于各自的 Mod。长度为 1–64，可包含小写 ASCII 字母、数字、`_`、`-`、`.` 或 `:`，不得有连续的点号。

| 操作 | 参数 | 成功数据 |
| --- | --- | --- |
| `window.open` | `id`、`title="Mod"`、`text=""`、`actions=[]` | 窗口快照。已有 ID 会更新并显示该窗口 |
| `window.update` | `id`，可选 `title`、`text`、`actions` | 更新后的窗口快照，省略的显示字段保留原值 |
| `window.close` | `id` | `id` |
| `window.list` | 空 | `windows`，按 ID 排序 |
| `desktop.geometry` | `id` | 窗口快照 |
| `desktop.set_geometry` | `id`，可选 `x`、`y`、`width`、`height` | 包含实际受约束几何信息的快照 |
| `menu.register` | `id`、`label`、`enabled=true`、`target="private"` | `id` |
| `menu.unregister` | `id` | `id` |
| `menu.list` | 空 | `actions`，按 ID 排序，包含 `id`、`label`、`enabled` |
| `menu.open` | 空 | `actions`，同时打开该 Mod 的动作弹出菜单 |

每个 Mod 可同时拥有四个窗口和 16 个菜单动作。每个窗口使用 520×400 的设计布局，最多显示八个动作按钮。每个动作是包含唯一 `id` 和 `label` 的对象。标题和标签最多占 128 个 UTF-8 字节，正文最多 4096 字节。窗口也提供该 Mod 注册的菜单。
快照包含 `id`、`title`、`visible`、`x`、`y`、`width` 和 `height`。几何信息使用桌面像素。输入必须是绝对值不超过 100000 的整数，尺寸必须为正值。宿主会将结果约束到显示器可用区域和缩放后的最小尺寸。几何变更保留设计内容布局，并继续使用宿主管理的缩放。

声明 `window_action`、`window_closed` 和 `menu_action` 以接收 UI 事件。窗口动作提供 `window_id`、`action_id`，菜单动作提供 `action_id`。窗口关闭提供 `window_id` 和 `reason`，原因为 `requested` 或 `dismissed`。停用或卸载时，宿主回收归属并使控件失效。

SDK 1.3 的单项菜单注册还支持 `target`。`private` 为默认值，显示在 Mod 自己的弹出菜单；`main` 和 `play` 分别加入桌宠右键菜单首页及玩法页。点击后均使用 `menu_action`。

<a id="menu-trees"></a>

### 菜单树与子菜单

`WorkshopMenu` 根据一棵菜单树创建动作项和子菜单。声明 `host` 能力，并订阅 `host_result` 和 `menu_action`。在 `mod_loaded` 或 `mode_start` 中注册，菜单显示与缩放由宿主处理。

| 操作 | 参数 | 成功返回的数据 |
| --- | --- | --- |
| `menu.anchors` | 空 | `anchors`，可用的注册目标 ID |
| `menu.register_tree` | `id`、`target="main"`、`items` | `id` |
| `menu.unregister_tree` | `id` | `id` |

`target` 可选择 `main`、`play`、`hoho`、`time`、`notes`、`life`、`money` 或 `sound`，对应桌宠右键菜单的首页、玩法、HOHO 棋牌、时间、便签、生活、金钱和声音分区。通过 `WorkshopMenu.ListAnchors` 查询当前宿主支持的目标。

每个节点包含 `id`、`label` 和可选的 `enabled=true`。节点有非空 `children` 数组时表示子菜单，否则表示动作。树中节点 ID 必须唯一，每棵树最多 64 个节点和四层，每个 Mod 最多注册 16 棵树。菜单名称最多占 128 个 UTF-8 字节。

`WorkshopMenu.Register` 使用相同菜单 ID 重新注册时，会原子替换整棵树。玩家点击可用的叶子动作后，宿主向该 Mod 发送 `menu_action`，字段包含 `menu_id` 和 `action_id`。禁用的父级同时禁用其后代。停用 Mod 会移除菜单树，并使之前的动作回调失效。

[棋社桌面助手示例](examples/managed-desktop-club/README.md)演示在 HOHO 分区添加子菜单，并和桌宠快捷按钮共用 C# 动作逻辑。

<a id="characters-dialogue-actions-tasks-and-challenges"></a>

## 角色、对白、动作、任务与挑战

记录持久保存在各 Mod 的内容命名空间中。ID 与宿主请求 ID 使用相同的稳定键语法。每类最多支持 24 条记录，注册返回已存储记录。角色和对白注册提供作者元数据及气泡对白。动作选择已有且已启用内容包中的表演。作者头像通过页面的图片资源绘制。

| 操作 | 参数 | 成功数据 |
| --- | --- | --- |
| `character.register` | `id`、`name`、`portrait_asset=""` | `id`、`name`、`portrait_asset` |
| `character.list` | `offset=0`、`limit=8` | 内容分页 |
| `dialogue.register` | `id`、`text`、`character_id=""` | `id`、`text`、`character_id` |
| `dialogue.list` | `offset=0`、`limit=8` | 内容分页 |
| `dialogue.show` | `id` | `id`，同时在气泡中显示该文本 |
| `action.register` | `id`、`pack_id`、`action_id` | `id`、`pack_id`、`action_id` |
| `action.list` | `offset=0`、`limit=8` | 内容分页 |
| `action.play` | `id` | 可用内容包接受表演后返回 `id` |
| `task.register` | `id`、`title`、`due_unix=0` | 任务记录，包含 `completed`、`reminded` |
| `task.list` | `offset=0`、`limit=8` | 内容分页 |
| `task.complete` | `id` | 完成后的任务记录 |
| `task.delete` | `id` | `id` |
| `schedule.poll` | 空 | `delivered`，已发送提醒数量 |
| `challenge.register` | `id`、`title`、`target` | 挑战记录，包含 `progress` |
| `challenge.list` | `offset=0`、`limit=8` | 内容分页 |
| `challenge.advance` | `id`、`amount=1` | 挑战记录，进度受目标值约束 |
| `activity.enter` | `id`、`title=id` | `activity`，包含 `id` 和 `title` |
| `activity.leave` | 空 | 空 `activity` 对象 |
| `activity.snapshot` | 空 | 当前 `activity`，或空对象 |
| `locale.register` | `id`、`translations`、`fallback="en"` | `id`、`translations`、`fallback` |
| `locale.resolve` | `id`、`language` 默认为宿主语言 | `id`、`language`、解析得到的 `text` |

内容分页包含 `entries`、`total`、`next_offset`。页长范围为 1–8，偏移量范围为 0–24，`next_offset=-1` 表示末页。每条记录编码后最多占 1024 个 UTF-8 字节。各文本的 UTF-8 字节上限分别为角色名称和动作引用 128、对白文本 512、任务和挑战标题及翻译文本 256、活动标题 128。

非空的 `character_id` 必须引用当前 Mod 注册的角色。`portrait_asset` 记录供作者绘制时使用的资源 ID。对白气泡包含已注册说话者的名称。任务截止时间使用 Unix 秒，范围为 0 至 4000000000，0 表示没有定时提醒。宿主每秒轮询一次活跃 Mod，在发出提醒前先持久记录已发送状态。重新声明任务会保留完成状态；截止时间相同时，也保留提醒状态。完成操作具有幂等性。

挑战目标值和增量范围为 1 至 2000000000，进度最多达到目标值。首次注册后目标值固定，重新声明时保留进度，到达目标时仅发送一次完成事件。活动状态在 Mod 运行期间保留，进入其他活动时先发出离开事件，再发出进入事件。

翻译映射最多包含八个语言键，每个键对应非空文本。语言键长度为 1–16，可包含字母、`_` 或 `-`。回退键必须存在于映射中。解析时先精确匹配请求的键，再使用声明的回退键。

声明对应事件以接收内容回调，事件字段值以字符串形式提供。

| 事件 | 字段 |
| --- | --- |
| `dialogue_shown` | `id`、`character_id` |
| `action_played` | `id` |
| `task_completed` | `id` |
| `reminder_due` | `id`、`title`、`due_unix` |
| `challenge_progress` | `id`、`progress`、`target` |
| `challenge_completed` | `id` |
| `activity_entered` | `id` |
| `activity_left` | `id` |

<a id="practice-games"></a>

## 本地练习游戏

这些操作创建带固定随机种子的独立本地练习牌桌。牌桌在 Mod 启用期间跨请求保留。每个 Mod 最多拥有四张牌桌。

| 操作 | 参数 | 成功返回的数据 |
| --- | --- | --- |
| `games.catalog` | 无 | `games`、支持的 Blackjack `rules`、`max_tables` |
| `games.start` | `table_id="main"`, `game="blackjack"`, `seed=0`, `stake=100`, `balance=1000`, `rules={}` | 牌桌快照 |
| `games.snapshot` | `table_id="main"` | 牌桌快照 |
| `games.action` | `table_id="main"`, `expected_sequence`, `command` | 更新后的牌桌快照 |
| `games.hint` | `table_id="main"` | `table_id`, `hint` |
| `games.next_round` | `table_id="main"`, `expected_sequence`, `seed=0` | 更新后的牌桌快照 |
| `games.reset` | `table_id="main"`, `expected_sequence` | 重置后的牌桌快照 |
| `games.close` | `table_id="main"` | `table_id`, `closed=true` |

游戏 ID 为 `blackjack`、`baccarat` 和 `landlord`。牌桌 ID 由 1–48 个小写字母、数字、`_` 或 `-` 组成。随机种子范围为 0–2147483647，下注额范围为 1–1000000，余额范围为 0–1000000000。重复使用牌桌 ID 会返回 `table_exists`。修改牌桌时必须把当前的 `state.sequence` 作为 `expected_sequence` 传入，过期状态会被拒绝并返回 `stale_sequence`。

牌桌数据包含 `table_id`、`game` 和 `state`，其中包括对应游戏的手牌、回合、阶段和结果字段。`legal_actions` 最多返回前八项，`action_history` 最多返回最近八项。为满足响应大小限制，这两个数组还可能进一步缩短，此时会附带原始的 `legal_actions_count` 或 `action_history_count`。`games.hint` 返回引擎当前建议的操作。

Blackjack 命令使用 `{ "type": "hit" }`、`stand`、`double` 或 `split`。
Baccarat 接受 `{ "type": "deal" }`，或带 `bets` 的 `bet` 命令。`bets` 是由 1–3 个 `{ "kind": "player", "amount": 100 }` 对象组成的数组，下注类型为 `player`、`banker` 和 `tie`。
Landlord 接受 `pass`、带 0–3 范围内 `score` 的 `bid`，或带 `cards` 的 `play`。每张牌包含 2–17 范围内的 `rank` 和 0–4 范围内的 `suit`，每条命令最多包含 20 张牌。游戏规则负责校验操作是否合法。

Blackjack 支持非空的 `rules` 对象。其选项及默认值为 `dealer_hits_soft_17=false`、`allow_double=true`、`allow_split=true`、`dealer_stand_total=17`、`natural_payout_numerator=3`、`natural_payout_denominator=2` 和 `deck_count=1`。停牌点数范围为 12–20，赔付分子和分母各为 1–10，牌副数为 1–8。其他游戏要求 `rules` 为空。

<a id="package-versions-and-dependencies"></a>

## 包版本与依赖

原有的 `WorkshopModDefinition` 构造函数继续受支持。新增属性默认使用包版本 `Version="1.0.0"`、最低 API 要求 `ApiVersion="1.0.0"`，依赖列表默认为空。

```csharp
public WorkshopModDefinition Describe() => new(
    "extension", "扩展示例", "扩展已安装的核心 Mod", false,
    new[] { "mod_loaded", "host_result" }, new[] { "host" })
{
    Version = "1.2.0",
    ApiVersion = "1.0.0",
    Dependencies = new[]
    {
        new WorkshopDependency("core", "1.0.0", "2.0.0"),
        new WorkshopDependency("optional_art", Optional: true)
    }
};
```

版本由三个数字段组成，每段范围为 0–65535，不能包含前导零。`ApiVersion` 表示最低宿主 API 版本要求，其主版本号必须与宿主相同。版本为 1.0.0 的宿主接受不高于 1.0.0 的 API 要求。每个包最多声明 32 项依赖，每个 ID 只能引用一次。版本下界包含在范围内，上界排除在范围外，空边界表示不设限制。包不能依赖自身。

宿主把已明确批准的包解析为确定的依赖优先顺序，同级依赖按 ID 排序。可选依赖缺失时允许启用。如果可选依赖已安装并启用，它也必须满足声明的版本范围。必需依赖不可用或版本不兼容时，依赖它的包会被阻止启用。循环依赖会阻止循环内的包及下游依赖者。重复 ID 会被拒绝。停用必需依赖会阻止依赖它的包，重新启用时会重新计算可用性。`mod.inspect` 返回最终的 `availability` 和失败 `reason`。

对于已启用的非游戏模式 hook，宿主按解析顺序将其声明的 `mod_loaded` 回调加入队列。独立游戏模式在玩家启动模式时运行 `mode_start`。包解析器可能报告 `invalid_package_metadata`、`duplicate_mod_id`、`incompatible_api`、`dependency_unavailable`、`dependency_version`、`dependency_cycle` 和 `dependency_blocked`。每个选中的包都需要明确选择本地 DLL 并批准其摘要。

<a id="built-in-window-tabs"></a>

## 内置窗口扩展页

| 操作 | 参数 | 成功返回的数据 |
| --- | --- | --- |
| `window_extension.register` | `id`, `feature_id`, `title`, `text=""`, `actions=[]`, `inputs=[]` | `id`, `feature_id` |
| `window_extension.update` | `id` 及注册操作支持的任意字段 | `id`, `feature_id` |
| `window_extension.remove` | `id` | `id` |
| `window_extension.list` | 无 | `extensions`，包含 `id`、`feature_id` 和 `title` |
| `window_extension.open` | `id` | `id`、原生功能窗口的 `feature_id` |
| `window_extension.close` | `id` | `id`，并返回标准页面 |

`feature_id` 可以选择 `inventory`、`shop`、`settings` 或 `workshop`。内置窗口标题栏中的 Mod 控件用于打开已注册页面。每个 Mod 最多注册八页。标题最多 96 个字符，正文最多 1024 个字符。动作格式为 `{id,label}`，输入框格式为 `{id,label,placeholder?}`。每页最多包含六个动作和四个输入框，控件 ID 必须唯一。订阅 `window_extension_action` 可接收 `feature_id`、`extension_id`、`action_id`，订阅 `window_extension_submit` 可接收 `feature_id`、`extension_id`、`input_id` 和 `text`。

<a id="authoring-settings-and-display-pages"></a>

## 设置与显示页面扩展

`WorkshopSettingsUi` 用于扩展正式设置窗口。`settings` 对应普通设置分类，`design` 对应「显示与语言」页（`display`）。两种 surface 都可以向设置页头的 Mod 选择框添加页面。可以在运行时查询已有的页面、控件和设置 ID。

| 操作 | 参数 | 成功返回的数据 |
| --- | --- | --- |
| `settings_ui.targets` | `surface`、可选的 `page`、`offset=0` | `pages`、分页的 `controls` 和 `settings`、各自总数、`next_offset` |
| `settings_ui.register_page` | `surface`, `id`, `title`, `tree?`, `placement="page"`, `target?`, `setting_ids?`, `host_setting_ids?` | `id`, `surface`, `generation` |
| `settings_ui.update_control` | `id`, `control_id`, `changes` | `id`, `surface`, `generation` |
| `settings_ui.register_override` | `surface`, `id`, `target`, `spec` | `id`, `surface`, `generation` |
| `settings_ui.open` | `id` | `id`, `surface`, `placement` |
| `settings_ui.unregister` | `id` | `id` |
| `settings_ui.list` | `offset=0` | 当前 Mod 的 `entries`、`total`、`next_offset` |
| `settings_ui.host_get` | `surface`, `id` | 官方设置当前的 `value`、类型和约束 |
| `settings_ui.host_set` | `surface`, `id`, `value` | 应用并保存后，规范化的官方设置快照 |

声明 API `1.3.0`、`host` 能力以及需要处理的事件。使用内嵌美术时还需声明 `images`。游戏版本需要同时支持 Settings UI 接口和原生点击修复。`page` 添加新页面，`section` 向目标页的滚动区域追加区块，`replace` 在原导航按钮下用 Mod 页面替换官方内容。使用 `section` 和 `replace` 时，将 `target` 设置为原生页面 ID。注册时需要提供控件树或至少一个设置 ID。再次注册相同 ID 会更新已有项。`UpdateControl` 修改已有树节点，并保留其输入草稿和焦点。移除替换项或停用 Mod 后，宿主恢复原页面。多个覆盖或替换项按所属 Mod 和条目 ID 的顺序决定优先级。

`setting_ids` 引用已通过 `settings.register` 声明的值，宿主绘制并保存开关、整数输入框和文本输入框。`host_setting_ids` 为目录中列出的官方设置绘制实际控件，包括显示倍率、语言、音频、行为和提醒偏好。这些控件及直接读写官方设置的操作都经过正常的设置应用与保存事务。目录会报告哪些目标支持追加区块、页面替换、样式覆盖或按钮动作覆盖。兑换和破坏性操作的确认页由宿主管理。

覆盖官方控件时，`spec` 接受该控件支持的 `text`、`tooltip`、`icon_asset`、`visible` 和 `enabled` 组合。对可接管按钮设置 `action_id` 后，后续点击会转发给 Mod。可根据目标控件类型查询兼容字段。例如，`sfx_preview`、`voice_preview` 和 `haoqing_random` 支持转发动作。移除覆盖后，缩放后的外观、可用状态和原处理逻辑都会恢复。

在 `WorkshopModDefinition.Events` 中声明需要订阅的事件。事件只发给所属 Mod，字段以标量字符串传递。`settings_ui_action` 包含 `surface`、`id`、`control_id`、`action_id` 和 `generation`。`settings_ui_submit` 包含提交的 `text`。`settings_ui_input` 报告通过 `notify_input` 开启输入通知的控件事件。
玩家提交界面中的设置后，`settings_ui_changed` 包含 `setting_id`、`scope`（`mod` 或 `host`）和已保存的 `value`。提交被拒绝时，界面恢复已保存的值，并通过 `settings_ui_error` 返回 `setting_id`、`scope` 和 `error`。直接请求通过 `host_result` 返回结果。

从 `OnEvent` 返回这些命令。在 `mod_loaded` 期间注册设置，等待成功的 `host_result` 后再打开表单。完整的[棋社助手示例](examples/managed-chess-club/README.md)演示了注册顺序和回调。

```csharp
WorkshopSettingsUi.RegisterSetting("declare-grid", "show_grid", "显示网格", true);
WorkshopSettingsUi.RegisterForm("add-form", "board_options", "棋盘选项", new[] { "show_grid" });
WorkshopSettingsUi.RegisterPage("redraw-display", "my_display", "显示与语言",
    new { id = "preview", type = "label", text = "棋社主题" },
    surface: WorkshopSettingsUi.Design, placement: WorkshopSettingsUi.Replace,
    target: "display", hostSettingIds: new[] { "interface_scale", "jiahao_scale", "locale" });
```

<a id="authored-control-trees"></a>

### 作者控件树

每个节点包含唯一的 `id` 和一个 `type`。宽高使用设计时的逻辑单位，并跟随宿主界面倍率缩放。每页最多包含 100 个节点，最大深度为八层。尺寸范围为 0–2048，图片和画布的宽高必须大于零。

| 类型 | 附加字段 |
| --- | --- |
| `column`, `row` | `children`、可选的 `align`（`start`、`center`、`end`） |
| `scroll` | `children` 必须包含一个子节点，可选 `follow` |
| `label`, `text` | `text`、可选的 `align` |
| `button` | `text`、可选的 `submit`，其值为输入节点 ID |
| `input` | 可选的 `placeholder`，提交的文本通过 `settings_ui_submit` 返回 |
| `image` | `asset_id`、`width`、`height`、可选的 `fit`（`contain`、`cover`、`stretch`） |
| `canvas` | `width`、`height`、可选的 `background` 和 `primitives` |

所有类型都接受 `width`、`height`、`grow`、`tone`、`visible`、`enabled` 和 `notify_input`。`tone` 可以为 `plain`、`muted`、`accent`、`primary` 和 `title`。画布最多接受 512 个图元。每个图元包含唯一的 `id`、`kind`、`x` 和 `y`。矩形还包含 `w`、`h` 和 `color`，圆形包含 `radius` 和 `color`，文字包含 `text` 和 `color`，图片包含 `w`、`h` 和 `asset_id`。颜色字符串使用 HTML 十六进制表示。通过 `WorkshopAsset` 声明图片 ID。

`UpdateControl` 接受适用于目标控件的 `text`、`placeholder`、`visible`、`enabled`、`align`、`tone`、`asset_id`、`fit`、`primitives` 和 `background` 字段。修改控件树结构或几何时，再次调用 `RegisterPage`。Settings UI 注册项的上限为每个 Mod 16 项，所有运行中的 Mod 共 64 项。ID 归所属 Mod 管理，通过 `Remove` 移除注册项。

<a id="animated-desktop-pets"></a>

## 动画桌宠

| 操作 | 参数 | 成功返回的数据 |
| --- | --- | --- |
| `pet.register` | `id`, `name`, `idle`, `actions` | 桌宠摘要 |
| `pet.list` | 无 | `pets`，当前 Mod 注册的桌宠摘要 |
| `pet.activate` | `id` | 桌宠摘要 |
| `pet.play` | `id`, `action_id` | `id`, `action_id` |
| `pet.restore` | 无 | `restored`，当前 Mod 拥有活动桌宠时，恢复宿主原本选中的角色 |
| `pet.unregister` | `id` | `id`，该桌宠处于活动状态时恢复宿主角色 |

声明 `host`、`images` 和 `pet`，并通过 `WorkshopAsset` 内嵌帧图。`idle` 格式为 `{frames,durations_ms}`，`actions` 中的每一项在相同结构上增加 `id`。`frames` 包含内嵌资源 ID。待机片段循环播放，动作结束后返回待机。每个片段最多包含 16 张尺寸相同的帧图，每帧时长范围为 16–10000 毫秒，片段总时长上限为 120 秒。每个 Mod 最多注册四个桌宠，每个桌宠最多八个动作，所有桌宠共用 1600 万解码像素预算。关闭模式或停用 Mod 后恢复原角色选择。新会话加载时需要重新注册。

<a id="desktop-pet-ui"></a>

## 桌宠快捷按钮、状态面板和名牌

SDK 1.3 的 `WorkshopPetUi` 使用同一套注册入口扩展桌宠旁的快捷按钮、状态面板和悬停名牌。声明 `host`，订阅 `host_result`。使用内嵌图片时再声明 `images`，图片 ID 来自 `WorkshopAsset`。新会话在 `mod_loaded` 或 `mode_start` 中重新注册。

| 操作 | 参数 | 成功返回的数据 |
| --- | --- | --- |
| `pet_ui.register` | `surface`、`id`、`spec` | `surface`、`id`、`generation` |
| `pet_ui.unregister` | `surface`、`id` | `surface`、`id` |
| `pet_ui.list` | 可选 `offset` | 当前 Mod 的 `entries`、`total`、`next_offset` |
| `pet_ui.snapshot` | 空 | `current_haoyi`、`dollars_tenths`、`rank`、`rank_title`、`reward_countdown` |

| `surface` | `spec` 字段与用途 |
| --- | --- |
| `quick_button` | 必填 `label`，可选 `tooltip`、`icon_asset`、`action_id` 和 `enabled`。`action_id` 默认等于条目 `id`，`enabled` 默认 `true`。 |
| 带 `target` 的 `quick_button` | 修改已有普通官方按钮的外观。指定 `target`，并提供 `tooltip` 或 `icon_asset` 中的至少一项。官方动作和启用状态继续由宿主处理。 |
| `status_row` | 必填 `label`、`value`，可选 `icon_asset` 和 `accent`，向状态面板追加只展示的状态行。 |
| `nameplate` | 提供 `subtitle`、`title`、`logo_asset`、`background_asset`、`accent` 中的至少一项。可用 `character_id` 限定该 Mod 自己的桌宠。自定义 `title` 必须同时提供 `character_id`，官方豪格仍会显示。 |

官方按钮目标为 `dialogue`、`rain`、`sandevistan`、`military_sandevistan`、`wulianghaozhu_domain` 和 `fumo_yuhaozi_domain`。宿主保留锁定、解锁及原按钮的动作处理。自定义按钮省略图片时使用宿主的默认工坊图标，省略提示时使用 `label`。按钮服从官方快捷按钮显隐设置、锁定状态和统一缩放。超过八个自定义按钮时使用固定布局分页。

玩家点击可用的自定义按钮后，宿主向所属 Mod 发送 `pet_ui_action`，字段包含 `surface`、`id`、`action_id` 和 `generation`。标签、值、称号、副标题最多 64 个字符，提示最多 160 个字符，均为单行文字。强调色使用 `#RRGGBB` 或 `#RRGGBBAA`。宿主校验内嵌图片格式、尺寸及解码预算，失败的注册更新保留之前的条目。

条目 ID 归属于各自的 Mod，并在不同 `surface` 中独立。使用相同 `surface` 和 `id` 重新注册可更新内容，并取得新的 `generation`。`pet_ui.list` 每页最多八项，内容较长时可能更少，继续使用返回的 `next_offset`，直到 `-1`。

每个 Mod 最多注册 16 个条目，其中最多一块名牌，全部运行中的 Mod 合计最多 64 个条目、六条额外状态行。状态行已满时，新条目返回 `status_row_quota`，已有条目仍可更新。每个 Mod 的 UI 图片共用 8 Mi 解码像素预算。

带 `character_id` 的名牌仅在所属 Mod 的匹配桌宠启用时显示，并优先于通用名牌。多个通用名牌或多个官方按钮外观发生冲突时，按所属 Mod ID 和注册条目 ID 的稳定顺序选择。停用 Mod 或关闭其玩法后，宿主移除条目、恢复官方外观，并拒绝过期的点击。普通官方角色缺少自定义名牌时继续显示官方豪格名牌。

`pet_ui.snapshot` 只读正式玩家状态。刀乐以十分之一为单位。`reward_countdown` 包含 `haoyi_seconds_remaining`、`haoyi_reward`、`dollars_seconds_remaining` 和 `dollars_reward_tenths`。Mod 可用这些快照构建自己的状态展示。

[棋社桌面助手示例](examples/managed-desktop-club/README.md)包含菜单、快捷按钮、状态行和头顶标记的完整注册及更新逻辑。

<a id="host-method-patches"></a>

## 宿主方法补丁

声明 `patches`，并在实现 `IWorkshopMod` 的同一个入口类中实现 `IWorkshopMethodPatches`。通过 `DescribeMethodPatches` 返回具名的 `WorkshopMethodPatch` 声明。在 `PatchMethod` 中返回 `WorkshopMethodOutcome.Pass`，或使用完整替换对象调用 `WorkshopMethodOutcome.Set`。上下文包含独立的 `JsonElement` 参数副本和当前结果。

| 方法 | 参数 | 结果 |
| --- | --- | --- |
| `blackjack.dealer_should_hit.v1` | `total`, `soft`, `stand_total`, `dealer_hits_soft_17` | `{value: bool}` |
| `blackjack.hand_payout.v1` | `outcome`, `wager`, `natural_numerator`, `natural_denominator` | `{value: integer}`，范围为 0–2147483647 |
| `workshop.bubble_text.v1` | `text` | `{text: string}`，最多 8192 个 UTF-8 字节 |

`Before` 可以替换参数。`Replace` 可以提供结果并跳过原始调用。`After` 可以替换结果。每个阶段内，宿主按依赖顺序运行补丁。已接受的替换值会传给后续补丁。补丁返回格式错误或回调失败时，宿主会停用该实例的对应阶段，并保留最后一个有效值或原始返回值。两个 Blackjack 方法只影响通过 `games.start` 打开的本地牌桌。

| 操作 | 参数 | 成功返回的数据 |
| --- | --- | --- |
| `patches.catalog` | 无 | `methods`, `stages` |
| `patches.status` | 无 | 当前 Mod 的 `failures`，包含 `id`、`method`、`stage` 和 `error` |

<a id="workshop-dlc"></a>

## DLC 依赖与可选内容

下例中，玩家需拥有支持者 DLC 才能运行 Mod。拥有子涵 DLC 的玩家还能使用扩展内容。准备好编译后的 DLL 和封面图，在 SDK 仓库根目录运行以下命令。

```sh
python3 package_workshop.py --dll DlcExample.dll --preview cover.png \
  --id dlc_example --title "DLC 示例" --output dlc_example_package \
  --required-dlc 5066260 --optional-dlc 5251570
```

| 打包参数 | `manifest.json` 中的整数数组 | 效果 |
| --- | --- | --- |
| `--required-dlc` | `required_dlc_app_ids` | 宿主在加载 DLL 前验证全部必需授权。运行中失去必需授权或暂时无法验证时，宿主会停用 Mod。 |
| `--optional-dlc` | `optional_dlc_app_ids` | 缺少可选授权仍可加载。作者应保留基础玩法，在代码中单独控制扩展功能。 |

可重复传入同一参数来声明多个 ID。每个 ID 在两组中合计只能出现一次。打包器省略空数组。仅支持官方的 `WorkshopDlc.Supporter`（5066260）和 `WorkshopDlc.Zihan`（5251570）。通过兼容的游戏版本发布时，只有必需项会同步到 Steam 原生 DLC 依赖。旧版游戏可能拒绝含任一新字段的清单，公开作品前请确认目标版本兼容。

查询授权需在 `Describe()` 中声明 `WorkshopHost.ApiVersion16`、`WorkshopCapabilities.Host` 和 `WorkshopEvents.HostResult`。每次玩法启动时调用 `WorkshopDlc.Query`，非玩法插件则在 `WorkshopEvents.ModLoaded` 时查询。查询结果含整数 `app_id` 和字符串 `state`。不支持的 ID 返回 `invalid_arguments`。订阅 `WorkshopEvents.DlcChanged`（`dlc_changed`）后可在运行中收到变更通知，事件中的 `app_id` 和 `state` 均为字符串。

只有 `owned` 才开启可选内容。`missing` 表示确认未拥有，`unknown` 表示暂时无法验证。不要从存档恢复授权。游戏内角色解锁条件仍需单独判断。

```csharp
using System;
using System.Collections.Generic;
using Jiahao.ModSdk;

public sealed class DlcExample : IWorkshopMod
{
    public WorkshopModDefinition Describe() => new(
        "dlc_example", "DLC 示例", "可选子涵扩展", true,
        new[] { WorkshopEvents.ModeStart, WorkshopEvents.ModeSelect,
                WorkshopEvents.HostResult, WorkshopEvents.DlcChanged },
        new[] { WorkshopCapabilities.Host }) { ApiVersion = WorkshopHost.ApiVersion16 };

    public IReadOnlyList<WorkshopCommand> OnEvent(WorkshopEvent ev)
    {
        if (ev.Name == WorkshopEvents.ModeStart)
            return new[] { WorkshopMode.SetText("基础玩法"), WorkshopDlc.Query("zihan", WorkshopDlc.Zihan) };

        if (WorkshopHost.TryReadResult(ev, out var result) && result.RequestId == "zihan")
            return ShowMode(result.Ok && result.Data.GetProperty("state").GetString() == "owned");

        if (ev.Name == WorkshopEvents.DlcChanged && ev.Fields["app_id"] == "5251570")
            return ShowMode(ev.Fields["state"] == "owned");

        return Array.Empty<WorkshopCommand>();
    }

    private static WorkshopCommand[] ShowMode(bool owned) =>
        new[] { WorkshopMode.SetText(owned ? "子涵扩展已启用" : "基础玩法") };
}
```

<a id="workshop-packages"></a>

## 工坊包

构建独立的插件 DLL，再向 `package_workshop.py` 传入 `--dll`、`--preview`、`--id`、`--title` 和 `--output`，生成包目录。ID 使用 `Describe()` 返回的值。目录包含清单、预览图和单个 `content/plugin.dll`。在 Steam 中订阅该条目后，通过明确的本地批准参数启动兼容的游戏版本。

```text
-- --trusted-workshop-mods --workshop-item=ITEM_ID --workshop-sha256=DLL_SHA256
```

使用可信来源提供的准确插件 SHA-256。游戏检查已安装的条目 ID、清单、DLL 字节和插件声明的 Mod 身份。订阅消失或批准的文件发生变化时，运行中的代码会被撤下。新 DLL 需要匹配的新 SHA-256。使用 `--no-trusted-code` 启动时，这些 DLL 都不会加载，其中也包括通过本地绝对路径选择的 DLL。

# 嘉豪 Mod SDK

简体中文 · [English](README.en.md)

嘉豪的 C# Mod 开发包，由 OddLemonStudio 维护。

**SDK 1.6.0 预览版** 支持声明[必需和可选 DLC](host-api.md#workshop-dlc)，并在运行中查询授权、接收变化通知。[查看变更与兼容说明](CHANGELOG.md#160)。

使用新字段或接口的 Mod 需要支持宿主 API 1.6.0 的游戏版本。转公开前，请确认目标 Steam 分支已经支持。只使用旧接口的 Mod 可以保留原来的最低 API 版本。

这个预览版支持用 C# 创建玩法、页面、图片和音频，也能接入社区背包和商店、练习桌、任务、窗口与包依赖。开发者可以给支持扩展的官方窗口添加分页、启用自己的动画桌宠，并通过带版本的 JSON 接口修改开放的宿主方法。

`WorkshopMenu` 可向桌宠右键菜单的八个分区添加菜单树。`WorkshopPetUi` 可注册桌宠快捷按钮、状态行和头顶名牌，并在停用 Mod 时恢复官方展示。

`WorkshopSettingsUi` 支持在设置窗口添加持久化设置、设计页和区块，修改官方控件或替换整个页面。请求与事件详见[宿主 API 文档](host-api.md)。运行 Mod 需要包含对应接口的嘉豪版本，Steam 游戏版本按独立流程发布。

配套的嘉豪测试构建可联调[独立画布窗口、画面特效实例、桌面动画与领域演出、宿主配置组（API 1.5.0 草案）](host-extensions.md)。[夜场牌局](examples/managed-play-window/README.md)演示从 HOHO 打开独立画布。

更新旧 Mod 时，如果使用了衣柜接口，请移除读取或修改穿戴状态的调用，以及对应的物品注册和商店条目，再重新构建。原有的人物注册接口继续可用。

## C# 调用

按业务选择方法。例如 `WorkshopInventory.Grant` 发放社区物品，`WorkshopMenu.RegisterTree` 注册多级菜单，`WorkshopPetUi.RegisterQuickButton` 添加桌宠按钮。方法参数可以直接通过 IDE 补全查看。1.4.0 中新增的具名方法需要相应 API 版本的游戏构建。

[C# 方法签名和参数](csharp-api.md) · [宿主回调和数据字段](host-api.md)

## 构建

安装 .NET 8 SDK 或支持以 .NET 8 为目标框架的更新版 SDK，然后在仓库根目录运行。

```sh
dotnet build examples/managed-community-counter/CommunityCounterMod.csproj -c Release
```

构建会生成以下文件。

- `sdk/bin/Release/net8.0/Jiahao.ModSdk.dll` 和 IDE 参数文档 `Jiahao.ModSdk.xml`
- `examples/managed-community-counter/bin/Release/net8.0/Jiahao.Example.CommunityCounterMod.dll`

新建 Mod 时，可以复制示例项目，也可以在 .NET 8 类库中引用 `Jiahao.ModSdk.dll`。游戏负责在运行时提供 SDK 程序集。打包时放入自己编译的插件 DLL 即可。

## 示例

| 示例 | 演示内容 |
| --- | --- |
| [DLC 授权示例](examples/managed-dlc/README.md) | 查询可选的子涵 DLC，授权变化时更新玩法页面 |
| [棋社桌面助手](examples/managed-desktop-club/README.md) | 注册 HOHO 子菜单、桌宠快捷按钮、状态行和头顶徽记，共用 C# 动作并在停用时清理 |
| [棋社助手](examples/managed-chess-club/README.md) | 保存设置、创建带内嵌图片和画布的设计工作台、修改官方按钮、重绘显示页并在停用时恢复 |
| [社区售货台](examples/managed-community-counter/README.md) | 注册收藏品和商店商品，购买后在独立背包窗口查看 |
| [背包社区页](examples/managed-official-panel/README.md) | 给官方背包窗口添加带按钮和文字输入的 C# 分页 |
| [动画桌宠](examples/managed-animated-pet/README.md) | 内嵌 PNG 帧，注册待机及动作动画，并启用和恢复桌宠 |
| [宿主方法补丁](examples/managed-method-patches/README.md) | 在支持且带版本的宿主方法上应用前置、替换及后置补丁 |
| [贴图画廊](examples/managed-texture-gallery/README.md) | 三个页面、作者内嵌的 PNG、画布排版和标记保存 |
| [骰子游戏](examples/managed-dice-game/README.md) | 输入、确定性逻辑、计时器、画布、分数和最高成绩保存 |
| [AI 对话](examples/managed-ai-chat/README.md) | 通过宿主连接 AI，显示对话并处理结果回调 |
| [专注奖励](examples/managed-focus-reward/README.md) | 响应专注计时完成事件 |
| [夜班](examples/managed-night-shift/README.md) | 在独立社区世界里调整补给和工作规则 |
| [软 17](examples/managed-blackjack/README.md) | 修改离线二十一点的庄家规则 |

棋社助手使用具名方法，需要 SDK API `1.4.0` 的游戏版本。其 `design` 扩展目标对应现有的「显示与语言」页面。[设置与设计 API](host-api.md#authoring-settings-and-display-pages)列出了可注册的内容、官方设置及事件。

构建其他示例时，指定相应的 `.csproj`。贴图画廊通过 `-p:WorkshopTexture=/absolute/path/to/your.png` 接收作者提供的 PNG。动画桌宠通过 `PetIdleFrame` 和 `PetStepFrame` 接收两张尺寸相同的 PNG 帧。

## 加载 Mod

选定你信任的 DLL，并计算该文件的 SHA-256。macOS 下可以给支持此功能的嘉豪应用传入以下参数。

```sh
plugin="$PWD/examples/managed-community-counter/bin/Release/net8.0/Jiahao.Example.CommunityCounterMod.dll"
digest="$(shasum -a 256 "$plugin" | cut -d ' ' -f1)"
open -n /absolute/path/to/Jiahao.app --args -- --trusted-workshop-mods \
  "--workshop-plugin=$plugin" "--workshop-sha256=$digest"
```

Windows 下，启动兼容的游戏可执行文件，在 `--` 之后传入相同的参数。每选一个 Mod，就提供一组 DLL 路径与摘要。玩法 Mod 从游戏的「玩点啥」菜单进入。使用 `--no-trusted-code` 可以在禁用本地代码的状态下启动。重编 DLL 后需要计算并批准新的摘要。「夜班」与二十一点实验台使用各自示例文档里的启动参数。

受信任的 C# 代码以游戏进程的权限运行。宿主提供 SDK 程序集，校验操作参数，并把 Mod 的服务状态保存到社区存档中。包依赖声明决定已批准 Mod 的加载顺序。每个插件以独立 DLL 交付。

## 打包到 Steam 创意工坊

用 Python 3 将插件 DLL 和预览图打包到新目录。预览支持 PNG、JPEG、WebP 或 GIF，大小最多 1 MiB。在支持扩容的游戏构建中，每个 MOD 最多声明 32 个内嵌资源，单个资源最多 4 MiB，含全部内嵌资源的 DLL 最多 8 MiB。

```sh
python3 package_workshop.py \
  --dll examples/managed-community-counter/bin/Release/net8.0/Jiahao.Example.CommunityCounterMod.dll \
  --preview /absolute/path/to/preview.png \
  --id community_counter --title "社区售货台" \
  --output /absolute/path/to/new-package
```

例如，加入 `--required-dlc 5066260 --optional-dlc 5251570` 表示整个 Mod 需要支持者 DLC，子涵 DLC 仅用于扩展功能。省略两个参数会保留旧包格式。详见[示例代码](examples/managed-dlc/DlcStatusMod.cs)。

输出包括 `manifest.json`、`content/plugin.dll` 和预览图。清单记录准确的文件大小和 SHA-256。通过兼容游戏版本的创意工坊创作界面提交包。订阅和下载后，需要明确批准该创意工坊条目和 DLL 摘要。

```sh
open -n /absolute/path/to/Jiahao.app --args -- --trusted-workshop-mods \
  "--workshop-item=<published_id>" "--workshop-sha256=<dll_sha256>"
```

将占位值替换为创意工坊发布条目的数字 ID 和包内 `content/plugin.dll` 的 SHA-256。下载更新后，代码须匹配新批准的摘要才能运行。加载多个 Mod 时，为每个条目提供各自的 ID 与摘要。也可以用 `--no-trusted-code` 禁用代码加载。打包工具只生成本地文件，SDK 源码和 Steam 游戏版本分别发布。

## 素材型完整角色包

将同一套皮肤的人物、动作和对白分包合成一个 `character_pack`，或检查已有角色包，请使用独立的 [`package_character_pack.py`](package_character_pack.py)。见[作者用法与 SDK 预检说明](character-packs.md)。

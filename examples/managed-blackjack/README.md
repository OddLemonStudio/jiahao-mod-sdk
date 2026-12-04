# 本地可信二十一点规则示例

这个 P0 示例独立于游戏程序集编译，把现有二十一点庄家规则改为软 17 要牌。项目只引用公开 SDK 和 .NET。

在仓库根目录构建。

```sh
dotnet build examples/managed-blackjack/Soft17Mod.csproj -c Release
```

插件产物为 `examples/managed-blackjack/bin/Release/net8.0/Jiahao.Example.Soft17Mod.dll`，作者 SDK 为 `sdk/bin/Release/net8.0/Jiahao.ModSdk.dll`。作者可以把 SDK 复制到独立项目，并把示例的 `ProjectReference` 改为普通程序集 `Reference`，通过 `HintPath` 指向该 SDK。宿主在运行时提供共享 SDK，分发插件时仅包含插件自己的 DLL。

插件 DLL 必须包含一个公开、具体的 `IBlackjackRulesMod` 实现，并提供公开无参构造函数。`GetBlackjackRules()` 返回 `BlackjackRules` 快照，游戏在每局开始时固定该规则。支持扩容的游戏构建接受一个最大 8 MiB 的独立 DLL，只加载宿主可解析的依赖。

只启用你明确信任的本地 DLL，并提供绝对路径与该文件的精确 SHA-256。重新编译后需要批准新的摘要。加载器对同一个字节缓冲区计算摘要并加载。摘要为空或不匹配时加载失败。摘要用于确认文件字节身份，代码可信程度仍需自行判断。

托管 Mod 使用游戏进程的权限执行，可以访问文件、网络和原生 API，也可以终止或阻塞进程。启用代码前需要自行判断其可信程度。这个 P0 通过显式选择本地文件加载，工坊下载与自动启用尚未接入。

## 运行离线牌桌

构建示例后，计算插件 DLL 的摘要。macOS 使用匹配版本导出应用的入口。

```sh
plugin="$PWD/examples/managed-blackjack/bin/Release/net8.0/Jiahao.Example.Soft17Mod.dll"
digest="$(shasum -a 256 "$plugin" | cut -d ' ' -f1)"
open -n /absolute/path/to/Jiahao.app --args -- --trusted-blackjack-lab "--plugin=$plugin" "--sha256=$digest" --seed=819
```

使用种子 819，在第一手牌停牌。S17 规则下庄家以 17 点结束，玩家输牌。H17 规则下庄家继续要牌至 22 点，玩家获胜。添加 `--no-trusted-code`，即可在同一牌桌使用默认规则，并忽略插件选择。

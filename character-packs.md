# 完整角色包：离线合包与预检

使用 Python 3.10 或更新版本，无需额外依赖。`package_character_pack.py` 处理素材型 `character_pack`，不生成 DLL、不启动游戏、不上传创意工坊。C# 插件仍用 `package_workshop.py`。

## 合包

准备同一套皮肤的一个 `character_pack`，以及所属的 `action_pack`、`dialogue_pack`。每个输入目录都应直接包含 `manifest.json`、预览图和 `content/mod_pack.json`。输出的父目录须已存在，`--output` 必须是尚不存在的新目录，且不能放在输入或 Steam 创意工坊内容目录内。候选可以用新的 `--id`，无需更改素材记录中的角色 ID。

Windows PowerShell 示例（从 SDK 目录运行，替换路径）：

```powershell
python package_character_pack.py merge `
  --base 'C:/my-work/parts/character' `
  --part 'C:/my-work/parts/actions' `
  --part 'C:/my-work/parts/dialogues' `
  --id my-skin-complete --title '我的皮肤（完整角色包）' `
  --output 'C:/my-work/candidates/my-skin-complete'
```

`--part` 可以重复。也可以改用 `--source-root` 和 `--series-title`，根据 `manifest.json` 的标题自动挑出一个编号齐全的系列。例如标题 `W 流畅版 · 原皮 01/22 · 人物与待机` 的系列名为 `W 流畅版 · 原皮`；不凭 Steam 数字目录名匹配。支持可选的 `--description` 来替换合包简介：

```powershell
python package_character_pack.py merge `
  --source-root 'C:/Program Files (x86)/Steam/steamapps/workshop/content/5001630' `
  --series-title 'W 流畅版 · 原皮' `
  --id w-smooth-base-complete --title 'W 流畅版 · 原皮（完整角色包）' `
  --output 'C:/my-work/candidates/w-smooth-base-complete'
```

输出保留主包预览和清单列出的原始素材，重新生成 `manifest.json` 与 `content/mod_pack.json`。合包先按原分包 ID 验证角色、动作和对话引用，再把已解析的 `character_pack_id` 和 `action_pack_id` 改为空字符串，表示当前包。完整包的本地角色引用也可省略 `character_pack_id`，不要填本包 ID。工具保留记录 ID、素材路径、帧序、时长和语音映射。冲突会报告两份来源，即使两个同名文件的字节相同也不会擅自覆盖。缺文件、找不到引用或摘要不匹配时，不会交付半成品，也不会修改输入。

本工具支持已安装分包使用的 `schema_version: 1` 人物、动作和对白格式，包括动作的 `frame_rate`、内嵌对白、语言语音映射，以及帧序列形式的领域立绘。相对素材路径和未指定包 ID 的角色、动作引用从原分包解析。动作分包的 `dialogue_id` 可以引用一并合包的对白分包，目标对白须属于同一角色，且若指定了动作，须指向该动作。物品包、托管 Mod 或未知的扩展字段会报错。

## DLC 依赖

SDK 1.6 的 `merge` 会读取主包和每个分包的 DLC 声明。也可在合包命令中追加 `--required-dlc 5066260 --optional-dlc 5251570`。这个示例要求玩家拥有支持者 DLC 才能使用整个角色包，子涵 DLC 为可选项。

- `manifest.json` 顶层的 `required_dlc_app_ids` 和 `optional_dlc_app_ids` 使用整数数组。只接受子涵（`5251570`）和支持者（`5066260`）。未声明时省略对应字段。
- 两个参数都可以重复传入不同的 ID。同一份清单或同一次命令行传参中，每个 ID 只能出现一次。多个来源声明同一项时，合包只保留一份，必需优先。命令行参数不能把分包中的必需项改成可选项。
- `merge` 和 `preflight` 的结果会列出非空的声明。离线预检只校验格式，不查询 Steam 授权。发布依赖 DLC 的包之前，请在支持 DLC 检查的游戏构建中分别验证有授权和无授权时的行为。旧版游戏可能忽略这些字段。

## 预检与上游戏验证

```powershell
python package_character_pack.py preflight 'C:/my-work/candidates/my-skin-complete'
```

`merge` 交付前也会运行同样的检查。成功时返回 `result: sdk-preflight-passed`，失败时退出码非零，并列出来源文件、字段或超出的预算。以下扩容规则**仅适用于 `content_type: character_pack`，继续使用 `schema_version: 1`**；不适用于单独发布的动作包、对白包或 C# 插件。

| 项目 | 上限（含边界） | 计数口径 |
| --- | ---: | --- |
| 未压缩包目录（`directory_bytes`） | 1,073,741,824 字节（1 GiB） | 递归相加每个实体文件的实际字节长度，包括根清单、单列预览、角色定义和全部素材。不是压缩包大小、文件系统分配块或 Steam 报告值。 |
| `manifest.json`（`manifest_bytes`） | 8,388,608 字节 | 根清单实际字节数 |
| `files[]`（`manifest_files`） | 32,768 项 | 含 `content/mod_pack.json`，不含根清单和单列预览；整个目录最多 32,770 个实体文件（`directory_files`）。 |
| `content/mod_pack.json`（`definition_bytes`） | 2,097,152 字节 | 角色定义实际字节数 |
| 普通素材单文件 | 8,388,608 字节 | 角色定义和预览分别按各自单独限额 |
| 单列预览图 | 1,048,576 字节 | 计入目录预算，不计入 `files[]` |

- `files[]` 允许 JSON、PNG、JPG/JPEG、WebP、MP3、OGG、WAV。预览图允许 PNG、JPG/JPEG、WebP、GIF；角色基础图允许 PNG、JPG/JPEG、WebP；待机和动作序列帧只允许 PNG；语音允许 MP3、OGG、WAV。SDK 按路径后缀检查，不解码播放媒体。
- 角色、动作、对白的记录数上限仍由原 schema 和目标宿主决定，未随目录扩容提高；SDK 预检不代替宿主的记录数检查。待机及每段动作序列最多 48 帧。工具核对引用、帧时长和所有清单文件的实际大小及 SHA-256，拒绝不安全路径、未声明文件、重复路径和符号链接。
- `--max-files`、`--max-directory-files`、`--max-manifest-bytes`、`--max-definition-bytes` 可以施加更严格的自定义预算，不能放宽上表的限制。

**宿主实测范围：** 两个 W 流畅版候选（原皮、恍惚）已在 Windows 嘉豪 `0.1.29` **源码工作版**（基线 `bc5325015` 加角色包扩容改动）验证；包内角色引用的空值写法不需要更改。这不代表已发行的 `0.1.29` 或任何 Steam 测试分支已支持。每次运行的 `sdk-preflight-passed` 只代表本地预检，实际导入、播放与兼容性应记录目标游戏构建和实测结果。

# Jiahao Mod SDK

[简体中文](README.md) · English

The C# author kit for Jiahao, maintained by OddLemonStudio.

**SDK 1.6.0 preview** adds [required and optional DLC](host-api.en.md#workshop-dlc), license queries and live change notifications. See the [changelog (Chinese)](CHANGELOG.md#160).

Mods using the new manifest fields or API need a game build with host API 1.6.0. Check the target Steam branch before making such a Mod public. Mods using only existing features can keep their current minimum API version.

This local preview supports C# game modes, pages, images and audio, community
inventory and shops, practice tables, tasks, windows and package dependencies.
Authors can add pages inside supported game windows, activate their own animated
desktop pet and patch supported host methods through versioned JSON contracts.
`WorkshopMenu` adds menu trees to eight pet right-click sections.
`WorkshopPetUi` registers pet quick buttons, status rows, and hover nameplates,
with official presentation restored when the Mod is disabled.

`WorkshopSettingsUi` adds persistent settings, design pages, inline sections,
official control overrides, and full page replacements in the Settings window.
The [host API reference](host-api.en.md) documents the request operations and events.
Use a compatible Jiahao build that includes this host API. Public SDK source
availability and a Steam game update are separate delivery steps.

<a id="c-api"></a>

[Draft host extensions (API 1.5.0)](host-extensions.md) cover standalone canvas windows, visual effect instances, desktop animations and domain presentations, and grouped host settings. The [play window example](examples/managed-play-window/README.md) requires a matching game build.

When updating a mod that used the wardrobe API, remove calls that read or change equipment, remove the corresponding item and shop registrations, and rebuild. Existing character registrations continue to work.

## C# API

Use the SDK methods for each feature. For example, `WorkshopInventory.Grant` grants an item, `WorkshopMenu.RegisterTree` adds a nested menu, and `WorkshopPetUi.RegisterQuickButton` adds a pet shortcut. The SDK builds an XML documentation file for IDE signature help. Each method and Mod declares its minimum host API version; existing SDK methods remain available on compatible older game builds.

[C# signatures and parameter guide (Chinese)](csharp-api.md) · [Host result fields and events (English)](host-api.en.md)

## Build

Install the .NET 8 SDK or a newer .NET SDK with .NET 8 targeting support. From the repository root, run:

```sh
dotnet build examples/managed-community-counter/CommunityCounterMod.csproj -c Release
```

The build produces `sdk/bin/Release/net8.0/Jiahao.ModSdk.dll` and
`examples/managed-community-counter/bin/Release/net8.0/Jiahao.Example.CommunityCounterMod.dll`.

For a new mod, copy the example project or reference `Jiahao.ModSdk.dll` from a .NET 8 class library. The game supplies the SDK assembly at runtime. Package the compiled plugin DLL on its own.

## Examples

| Example | What it demonstrates |
| --- | --- |
| [DLC status](examples/managed-dlc/DlcStatusMod.cs) | Query the optional Zihan DLC and update the game mode when its license changes |
| [Desktop Chess Club](examples/managed-desktop-club/README.md) | HOHO submenu, pet shortcut, status row, and head badge with shared C# actions and disable cleanup |
| [Chess Club](examples/managed-chess-club/README.md) | Persistent settings, a design workbench with embedded art and canvas, official button overrides, full Display page redraw and disable restoration |
| [Community counter](examples/managed-community-counter/README.md) | Register a collectible and shop offer, buy it, open an independent inventory window |
| [Official panel](examples/managed-official-panel/README.md) | Add a page with C# buttons and text input to the built-in inventory window |
| [Animated pet](examples/managed-animated-pet/README.md) | Embed author PNG frames, register idle and action animations, activate and restore the desktop pet |
| [Method patches](examples/managed-method-patches/README.md) | Apply before, replace and after patches to supported versioned host methods |
| [Texture gallery](examples/managed-texture-gallery/README.md) | Three pages, an author-provided embedded PNG, canvas placement and durable marks |
| [Dice game](examples/managed-dice-game/README.md) | Input, deterministic logic, timers, canvas, score and saved best result |
| [AI chat](examples/managed-ai-chat/README.md) | Host-mediated AI connection, transcript and result callbacks |
| [Focus reward](examples/managed-focus-reward/README.md) | React to completed focus sessions |
| [Night Shift](examples/managed-night-shift/README.md) | Supply and work policies in an isolated community world |
| [Soft 17](examples/managed-blackjack/README.md) | Change the offline Blackjack dealer rule |

The Chess Club example uses named methods and requires a game build with SDK API `1.4.0`. Its `design` surface targets the existing
Display & Language page. The [Settings UI reference](host-api.en.md#authoring-settings-and-display-pages)
lists the supported registrations, official settings, and events.

Build other examples by choosing their `.csproj`. The texture gallery requires
your PNG through `-p:WorkshopTexture=/absolute/path/to/your.png`. The animated pet
requires your two same-size PNG frames through `PetIdleFrame` and `PetStepFrame`.

## Load a Workshop Mod

Select a DLL you trust and compute the SHA-256 of that exact file. On macOS, a
compatible exported app accepts these arguments.

```sh
plugin="$PWD/examples/managed-community-counter/bin/Release/net8.0/Jiahao.Example.CommunityCounterMod.dll"
digest="$(shasum -a 256 "$plugin" | cut -d ' ' -f1)"
open -n /absolute/path/to/Jiahao.app --args -- --trusted-workshop-mods \
  "--workshop-plugin=$plugin" "--workshop-sha256=$digest"
```

On Windows, launch the compatible game executable with the same arguments after
`--`. Repeat the plugin and hash pair for each selected Mod. Open the mode from
the game's Play menu. `--no-trusted-code` provides recovery with local code
disabled. Rebuilding a DLL requires its updated hash. Night Shift and the
Blackjack lab use their own documented launch flags.

Trusted C# runs with the game's process privileges. The host owns the SDK
assembly, validates operation values and keeps Mod service state in community
saves. Package dependency declarations order approved Mods. Each plugin remains
a standalone DLL with the shared SDK supplied by the game.

## Package for Steam Workshop

Use Python 3 to package your standalone DLL and preview image into a new output
directory. A preview can be PNG, JPEG, WebP or GIF and contain up to 1 MiB. The
DLL can contain up to 8 MiB, including its embedded resources, in game builds with the expanded limits. Each Mod may declare up to 32 embedded assets, each up to 4 MiB.

```sh
python3 package_workshop.py \
  --dll examples/managed-community-counter/bin/Release/net8.0/Jiahao.Example.CommunityCounterMod.dll \
  --preview /absolute/path/to/preview.png \
  --id community_counter --title "Community counter" \
  --output /absolute/path/to/new-package
```

Add `--required-dlc 5066260 --optional-dlc 5251570` to require the Supporter DLC and make the Zihan DLC optional. Omit both flags to keep the original package format. See the [working example](examples/managed-dlc/DlcStatusMod.cs).

The output contains `manifest.json`, `content/plugin.dll` and the preview image.
The manifest records the exact byte sizes and SHA-256 values. Submit the package
through the compatible game's Workshop authoring flow. After subscribing and
downloading, approve the published item and its DLL hash explicitly.

```sh
open -n /absolute/path/to/Jiahao.app --args -- --trusted-workshop-mods \
  "--workshop-item=<published_id>" "--workshop-sha256=<dll_sha256>"
```

Replace both placeholders with the published numeric item ID and the SHA-256 of
the packaged `content/plugin.dll`. A downloaded update must match its newly
approved hash before its code can run. Repeat each item and hash pair for
additional Mods. Use `--no-trusted-code` to recover with code loading disabled.
The packager creates local files. Source publication and the Steam game build
that consumes them each have their own rollout status.

## Asset-only character packs

Use [`package_character_pack.py`](package_character_pack.py) to merge a skin’s character, action, and dialogue parts into one `character_pack`, or to check an existing pack offline. See the [authoring and preflight guide (Chinese)](character-packs.md).

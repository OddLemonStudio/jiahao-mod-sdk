# C# host API reference

[简体中文](host-api.md) · English

This guide describes the current local trusted C# author API. Compile against
`Jiahao.ModSdk`, select the resulting DLL explicitly, and pin its SHA-256 when
starting the game. Trusted code executes with the game's process privileges.
The host supplies the operations below through validated requests.

See the [named C# methods and parameters](csharp-api.md) for method signatures. This guide describes the host payloads, results, and limits.

**SDK 1.6.0 preview** adds [DLC requirements and ownership events](#workshop-dlc). These features require a compatible game build. Mods that only use older APIs can keep their existing minimum API version.

[Draft API 1.5.0 host extensions](host-extensions.md) specify standalone canvas windows, visual effect instances, desktop animations and domain presentations, and grouped host settings.

## Requests and results

Declare `WorkshopCapabilities.Host` and `WorkshopEvents.HostResult` in `Describe()`. Return commands from named C# methods in `OnEvent()`. The host executes the queued requests and emits `host_result` on later frames.
`WorkshopHost.TryReadResult()` yields `RequestId`, `Operation`, `Ok`, `Error`,
and `Data`, a detached `JsonElement` object. A failed request has an error code
and an empty data object. Property names in request records use snake_case.

```csharp
using System;
using System.Collections.Generic;
using Jiahao.ModSdk;

public sealed class CommunityExample : IWorkshopMod
{
    public WorkshopModDefinition Describe() => new(
        "community_example", "Community example", "An author-owned inventory", true,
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
                WorkshopMode.SetTitle("Community example"),
                WorkshopInventory.Register("register_token", id: "token", name: "Community token", stackLimit: 99)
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

A request ID is 1–64 ASCII letters, digits, `_` or `-`, beginning with a letter
or `_`. It must be unique within its event batch. Each batch allows eight host
requests. Request JSON and result data each have an 8192-byte UTF-8 limit.
The host processes up to 16 queued entries per frame and 32 requests per Mod
per second. Excess requests return `host_rate_limited`. A Mod with more than
16 outstanding queued requests faults with `host_queue_full`. Stopping or disabling a
Mod withdraws its queued callbacks, windows, menus, activities and practice tables.
To settle a transaction when a mode ends, send the request and wait for its
`host_result` before returning `mode_end`.

Tables below list required keys directly. `key=value` gives an optional key and
its default. Send `{}` for operations whose arguments are empty. Integer fields
accept finite whole JSON numbers within the stated range. Unknown operations
return `unsupported_operation`. Domain validation can return a more specific
error, including unavailable resources, invalid IDs or a failed transaction.

## Discovery, inspection and settings

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `mod.operations` | Empty | `operations`, sorted supported operation names |
| `mod.validate_request` | `operation` | `operation`, `supported`. Checks operation availability |
| `mod.inspect` | `id` optional, defaults to this Mod's ID | Public package metadata, `enabled`, `availability` and dependency failure `reason` when blocked |
| `mod.preview` | `id`, `version="1.0.0"`, `api_version="1.0.0"`, `dependencies=[]` using the fields described below | Candidate `status` (`status` and `error` fields), `ordered_ids` and `diagnostics` for the proposed selection. Uses the active selection and does not load code or change activation |
| `host.environment` | Empty | `api_version`, `locale`, `interface_scale`, `platform` |
| [`dlc.query`](#workshop-dlc) | `app_id` (integer, official DLC only) | `app_id` and `state` (`owned`, `missing` or `unknown`) |
| `metrics.snapshot` | Empty | `requests`, `failures`, `last_duration_us` for this Mod, measured before this request |
| `settings.register` | `id`, `label`, `type`, `default` | Setting snapshot with `id`, `label`, `type`, `default`, `value` |
| `settings.list` | `offset=0` | `settings` (up to 8, sorted by ID), `total`, `next_offset` (`-1` at the end) |
| `settings.get` | `id` | Setting snapshot |
| `settings.set` | `id`, `value` | Updated setting snapshot |
| `settings.reset` | `id` | Setting snapshot using its default |

Settings are local to the Mod. Register up to 16 settings per running Mod.
Labels contain at most 96 characters. Types are `bool`, `int` and `text`.
Integer values range from -2147483647 through 2147483647. The JSON encoding of
a text value occupies at most 256 UTF-8 bytes. Values persist, while definitions
are declared again when the Mod loads. Render the setting controls in your own
page or window using these operations, or attach them to the built-in Settings
window with `WorkshopSettingsUi`.

## Community profile, inventory and commerce

Each Mod has its own durable community profile, item catalog, holdings and
transaction history. Community cash starts at 1000 tenths. Money amounts ending
in `_tenths` use tenths of a dollar. Stock prices ending in `_cents` use cents.
Keep those units when displaying and computing values.

Item and offer input IDs are local IDs of 1–64 lower-case ASCII letters, digits,
`.`, `_` or `-`, beginning with a letter or digit. The host returns a namespaced
ID such as `sdk:community_example:token`. Continue passing your original local
ID to request operations. Registering the same definition again is idempotent.
Changing an existing item or offer definition returns `definition_conflict`.
Each catalog supports 64 item definitions and 64 offers.

Financial, inventory and work mutations accept an optional
`request_id`. Supply a stable ID when retrying the same business action.
Use the same lower-case ID syntax as community item and offer IDs.
The host namespaces its transaction receipt by Mod, operation and that ID.
If omitted or empty, the host generates an ID for the transaction. The outer
`requestId` correlates responses. The optional `transactionId` identifies a transaction for deduplication.

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `profile.read` | Empty | `dollars_tenths`, `current_haoyi`, `peak_haoyi`, `stock_holdings`, `revision` |
| `profile.history` | `offset=0` | `records`, total `count`, `net_tenths`, with up to 12 history records |
| `profile.credit` | `amount_tenths`, `request_id` optional | Transaction result |
| `profile.spend` | `amount_tenths`, `request_id` optional | Transaction result |
| `inventory.register` | `id`, `name`, `description=""`, `type="collectible"`, `stack_limit=99`, `haoyi_reward=0` | Namespaced `id`, `local_id` |
| `inventory.list` | `offset=0` | `items`, `count`, `offset`, `next_offset` |
| `inventory.grant` | `item_id`, `quantity=1`, `request_id` optional | Transaction result |
| `inventory.consume` | `item_id`, `quantity=1`, `request_id` optional | Transaction result for inventory deduction |
| `inventory.use` | `item_id`, `quantity=1`, `request_id` optional | Transaction result for a consumable, including its community Haoyi reward |
| `shop.register` | `id`, `item_id`, `price_tenths`, `quantity=1` | Namespaced offer `id`, `local_id` |
| `shop.list` | `offset=0` | `offers`, `count`, `offset`, `next_offset` |
| `shop.purchase` | `offer_id`, `quantity=1`, `request_id` optional | Transaction result |
| `work.status` | Empty | `dollars_tenths`, `cooldown_until`, `now_unix`, `available` |
| `work.start` | `stake_tenths`, `request_id` optional | Production work settlement result in the community profile |

Credit, spend and work stake amounts range from 1 through 9999999.
Item names have at most 96 characters and descriptions at most 500.
Item types are `collectible` and `consumable`. Stack limits range from 1 through 999.
Consumables require a stack limit greater than 1. The `haoyi_reward` per consumable ranges from 0 through 999999.
Unique items can be granted one at a time. Consumption requires a stackable
item. Grant, consume and use quantities range from 1 through 999 and respect
ownership and stack limits. Offer prices range from 0 through 9999999 and an
offer's supplied quantity from 1 through 999. Purchase quantity ranges from
1 through 99 and multiplies that offer quantity.

Inventory entries include `item_id`, `display_name`, `description`, `item_type`,
`quantity`, `owned` and `stack_limit`. Additional fields depend on item type,
including `haoyi_reward` and `available_action`.
Offer entries include `offer_id`, `item_id`, `price_dollars` in tenths,
`quantity`, `locked`, `lock_reason`, ownership and purchase capacity.
Transaction results carry production settlement fields such as `success`,
`reason` and `transaction_id`, with operation-specific deltas. Failures surface
through `WorkshopHostResult.Error`.

Inventory and offer pages contain at most 12 entries and may be shortened to
fit the result size limit. Continue at `next_offset` until it reaches `count`.
History offsets and inventory/offer offsets range from 0 through 1000000.

## Historical market and community trading

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `stocks.list` | Empty | `stock_ids` |
| `stocks.history` | `stock_id`, `offset=0`, `limit=12` | `candles`, total bar `count`, `dataset_id` |
| `stocks.account` | Empty | Same community account fields as the profile snapshot |
| `stocks.quote` | `stock_id`, `quantity=1`, `side="buy"` | Executable quote result |
| `stocks.order` | `stock_id`, `quantity=1`, `side="buy"`, `request_id` optional | Current-quote transaction result |

Use a stock ID from the catalog. History reads 1–12 bars per request.
Its offset ranges from 0 through `count-1`. Candles include `open_cents`,
`high_cents`, `low_cents`, `close_cents`, `volume` and `timestamp_unix`.
Buy and sell quantities range from 1 through 999999. Orders use `buy` or `sell`
and validate community cash or holdings. An order obtains a fresh quote and
submits it with the matching market revisions. Quote fields include
`market_revision`, `quote_revision`, `unit_price_cents`, `base_price_cents`,
`impact_bps`, `impact_cents`, `fee_tenths`, `fee_base_tenths`, `notional_cents`,
`settlement_tenths`, `quantity`, `dollars_delta` and `holding_delta`.

## Windows, menus and desktop geometry

Windows and menu IDs belong to their owning Mod. Use 1–64 lower-case ASCII
letters, digits, `_`, `-`, `.`, or `:`, with no consecutive dots.

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `window.open` | `id`, `title="Mod"`, `text=""`, `actions=[]` | Window snapshot. An existing ID updates and shows that window |
| `window.update` | `id`, optional `title`, `text`, `actions` | Updated window snapshot. Omitted presentation fields retain their values |
| `window.close` | `id` | `id` |
| `window.list` | Empty | `windows`, sorted by ID |
| `desktop.geometry` | `id` | Window snapshot |
| `desktop.set_geometry` | `id`, optional `x`, `y`, `width`, `height` | Snapshot containing the actual constrained geometry |
| `menu.register` | `id`, `label`, `enabled=true`, `target="private"` | `id` |
| `menu.unregister` | `id` | `id` |
| `menu.list` | Empty | `actions`, sorted by ID, containing `id`, `label`, `enabled` |
| `menu.open` | Empty | `actions`, also opens the Mod's action popup |

A Mod may own four simultaneous windows and 16 menu actions. Each window has an
authored 520×400 layout and can present eight action buttons. Each action is an
object with unique `id` and `label`. Titles and labels occupy at most 128 UTF-8
bytes, body text at most 4096. Windows also expose the Mod's registered menu.
Snapshots contain `id`, `title`, `visible`, `x`, `y`, `width` and `height`.
Geometry is in desktop pixels. Input values are whole numbers with absolute
value at most 100000, sizes are positive, and the host constrains the result to
the usable display and scaled minimum size. Geometry changes preserve the
authored content layout and host-managed scale.

Declare `window_action`, `window_closed` and `menu_action` to receive UI events.
A window action supplies `window_id`, `action_id`. A menu action supplies
`action_id`. Closing supplies `window_id` and `reason`, either `requested` or
`dismissed`. Disable/unload cleanup withdraws ownership and invalidates controls.


On SDK 1.3, a single registered menu action also accepts `target`. The default
`private` target uses the Mod's popup. `main` and `play` add the action to the
pet's main right-click menu and play page. They deliver `menu_action`.

<a id="menu-trees"></a>

### Menu trees and submenus

`WorkshopMenu` creates actions and submenus from a tree. Declare `host` and
subscribe to `host_result` and `menu_action`. Register during `mod_loaded` or
`mode_start`. The host controls menu presentation and scale.

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `menu.anchors` | Empty | `anchors`, the available target IDs |
| `menu.register_tree` | `id`, `target="main"`, `items` | `id` |
| `menu.unregister_tree` | `id` | `id` |

The targets are `main`, `play`, `hoho`, `time`, `notes`, `life`, `money`, and
`sound`. They identify the pet's main, play, HOHO card games, time, notes, life,
money, and sound right-click pages. `WorkshopMenu.ListAnchors` discovers the
current host's targets.

Each node has `id`, `label`, and optional `enabled=true`. A nonempty `children`
array makes it a submenu. Otherwise, it is an action. IDs are unique within a
tree. Each tree allows 64 nodes and four levels. A Mod may register 16 trees.
Labels occupy at most 128 UTF-8 bytes.

Calling `WorkshopMenu.Register` with the same menu ID replaces the whole tree
atomically. Selecting an enabled leaf sends `menu_action` to its owner with
`menu_id` and `action_id`. A disabled ancestor disables its descendants.
Disabling the Mod removes its trees and invalidates their previous callbacks.

The [Desktop Chess Club example](examples/managed-desktop-club/README.md) adds
an HOHO submenu and shares its C# action logic with a pet quick button.

## Characters, dialogue, actions, tasks and challenges

Records persist in their Mod's content namespace. IDs follow the same stable
key syntax as host request IDs. Each category supports 24 records. Registration
returns the stored record. Character and dialogue registration supplies author
metadata and bubble dialogue. Actions select existing enabled content-pack
performances. Render authored portraits through your page's image assets.

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `character.register` | `id`, `name`, `portrait_asset=""` | `id`, `name`, `portrait_asset` |
| `character.list` | `offset=0`, `limit=8` | Content page |
| `dialogue.register` | `id`, `text`, `character_id=""` | `id`, `text`, `character_id` |
| `dialogue.list` | `offset=0`, `limit=8` | Content page |
| `dialogue.show` | `id` | `id`, also presents its text in a bubble |
| `action.register` | `id`, `pack_id`, `action_id` | `id`, `pack_id`, `action_id` |
| `action.list` | `offset=0`, `limit=8` | Content page |
| `action.play` | `id` | `id`, after an available pack performance is accepted |
| `task.register` | `id`, `title`, `due_unix=0` | Task record with `completed`, `reminded` |
| `task.list` | `offset=0`, `limit=8` | Content page |
| `task.complete` | `id` | Completed task record |
| `task.delete` | `id` | `id` |
| `schedule.poll` | Empty | `delivered`, number of reminders delivered |
| `challenge.register` | `id`, `title`, `target` | Challenge record with `progress` |
| `challenge.list` | `offset=0`, `limit=8` | Content page |
| `challenge.advance` | `id`, `amount=1` | Challenge record with bounded progress |
| `activity.enter` | `id`, `title=id` | `activity`, containing `id` and `title` |
| `activity.leave` | Empty | Empty `activity` object |
| `activity.snapshot` | Empty | Current `activity`, or an empty object |
| `locale.register` | `id`, `translations`, `fallback="en"` | `id`, `translations`, `fallback` |
| `locale.resolve` | `id`, `language` defaults to host locale | `id`, `language`, resolved `text` |

Content pages contain `entries`, `total`, `next_offset`. Their limit is 1–8,
offset is 0–24, and `next_offset=-1` marks the final page. Each encoded record
fits within 1024 UTF-8 bytes. Individual text limits in UTF-8 bytes are 128 for
character name and action references, 512 for dialogue text, 256 for task and
challenge titles and translated text, and 128 for activity titles.

A nonempty `character_id` must reference a character registered by this Mod.
`portrait_asset` records an asset ID for the author to use when rendering.
Dialogue bubbles include the registered speaker's name. Task due times are Unix
seconds, from 0 through 4000000000. Zero means no scheduled reminder. The host
polls active Mods once per second and marks a reminder delivered durably before
emitting it. Redeclaring a task retains completion and retains reminder state
when its due time matches. Completion is idempotent.

Challenge targets and increments range from 1 through 2000000000. Progress
clamps to the target. A target remains fixed after first registration, progress
survives redeclaration, and completion emits once upon reaching that target.
Activity state lasts for the running Mod. Entering a different activity emits
leave followed by enter.

Translations map up to eight language keys to nonempty text. Language keys are
1–16 letters, `_` or `-`. The fallback key must exist in the map. Resolution
uses an exact requested key, then the declared fallback.

Declare the corresponding events to receive content callbacks. Event field
values arrive as strings.

| Event | Fields |
| --- | --- |
| `dialogue_shown` | `id`, `character_id` |
| `action_played` | `id` |
| `task_completed` | `id` |
| `reminder_due` | `id`, `title`, `due_unix` |
| `challenge_progress` | `id`, `progress`, `target` |
| `challenge_completed` | `id` |
| `activity_entered` | `id` |
| `activity_left` | `id` |

## Practice games

These operations create separate seeded local practice tables. Tables survive
requests during the Mod's active lifetime. Each Mod may own four tables.

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `games.catalog` | Empty | `games`, supported Blackjack `rules`, `max_tables` |
| `games.start` | `table_id="main"`, `game="blackjack"`, `seed=0`, `stake=100`, `balance=1000`, `rules={}` | Table snapshot |
| `games.snapshot` | `table_id="main"` | Table snapshot |
| `games.action` | `table_id="main"`, `expected_sequence`, `command` | Updated table snapshot |
| `games.hint` | `table_id="main"` | `table_id`, `hint` |
| `games.next_round` | `table_id="main"`, `expected_sequence`, `seed=0` | Updated table snapshot |
| `games.reset` | `table_id="main"`, `expected_sequence` | Reset table snapshot |
| `games.close` | `table_id="main"` | `table_id`, `closed=true` |

Game IDs are `blackjack`, `baccarat`, `landlord`. Table IDs are 1–48 lower-case
letters, digits, `_` or `-`. Seed ranges from 0 through 2147483647, stake from
1 through 1000000, and balance from 0 through 1000000000. A repeated table ID
returns `table_exists`. Mutations require the current `state.sequence` as
`expected_sequence` and reject stale state with `stale_sequence`.

Table data contains `table_id`, `game`, and `state`, including game-specific
hand, turn, phase and outcome fields. `legal_actions` returns at most the first
eight entries and `action_history` at most the last eight. These arrays may be
shortened further to fit the response, with the original `legal_actions_count`
or `action_history_count` supplied when shortened. `games.hint` provides the
engine's current suggested action.

Blackjack commands use `{ "type": "hit" }`, `stand`, `double` or `split`.
Baccarat accepts `{ "type": "deal" }` or a `bet` command with `bets`, an array
of 1–3 `{ "kind": "player", "amount": 100 }` objects. Bet kinds are `player`,
`banker` and `tie`. Landlord accepts `pass`, `bid` with `score` from 0 through 3,
or `play` with `cards`. Each card has `rank` from 2 through 17 and `suit` from
0 through 4, with at most 20 cards per command. Game rules validate legality.

Only Blackjack accepts a nonempty `rules` object. Its options and defaults are
`dealer_hits_soft_17=false`, `allow_double=true`, `allow_split=true`,
`dealer_stand_total=17`, `natural_payout_numerator=3`,
`natural_payout_denominator=2` and `deck_count=1`. Stand total ranges from
12 through 20, each payout component from 1 through 10, decks from 1 through 8.

## Package versions and dependencies

The original `WorkshopModDefinition` constructor remains supported. Additional
properties default to package `Version="1.0.0"`, required `ApiVersion="1.0.0"`,
and no dependencies.

```csharp
public WorkshopModDefinition Describe() => new(
    "extension", "Extension", "Extends an installed core Mod", false,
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

Versions use three numeric components, each from 0 through 65535, without
leading zeroes. `ApiVersion` is the minimum host API version and must share the
host's major version. A host at 1.0.0 accepts requirements through 1.0.0.
Each package supports up to 32 dependencies and references each ID once.
Minimum bounds are inclusive, maximum bounds exclusive, and empty bounds are
unrestricted. A package cannot depend on itself.

The host resolves the explicitly approved package selections into deterministic
dependency-first order, using sorted IDs to resolve ties. A missing optional
dependency permits activation. An installed and enabled optional dependency
must satisfy its declared range. Required unavailable or incompatible
dependencies block their consumers. Cycles block their members and downstream
consumers. Duplicate IDs are rejected. Disabling a required dependency blocks
its consumers, and re-enabling recomputes their availability. `mod.inspect`
exposes the resulting `availability` and failure `reason`.

Declared `mod_loaded` callbacks are queued for active non-mode hooks in resolved
order. Independent game modes run `mode_start` when the player starts the mode.
The package resolver reports `invalid_package_metadata`, `duplicate_mod_id`,
`incompatible_api`, `dependency_unavailable`, `dependency_version`,
`dependency_cycle` and `dependency_blocked`. Local DLL selection and hash
approval apply to every selected package.

## Built-in window tabs

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `window_extension.register` | `id`, `feature_id`, `title`, `text=""`, `actions=[]`, `inputs=[]` | `id`, `feature_id` |
| `window_extension.update` | `id` plus any fields from register | `id`, `feature_id` |
| `window_extension.remove` | `id` | `id` |
| `window_extension.list` | Empty | `extensions` with `id`, `feature_id` and `title` |
| `window_extension.open` | `id` | `id`, `feature_id` of the native feature window |
| `window_extension.close` | `id` | `id`. Returns to the standard page |

Choose `inventory`, `shop`, `settings` or `workshop` for `feature_id`. The Mod
control in the built-in window header opens registered tabs. A Mod can register
eight tabs. Titles have up to 96 characters and bodies up to 1024. An action is
`{id,label}` and an input is `{id,label,placeholder?}`. Each tab allows six
actions and four inputs, with unique control IDs. Subscribe to
`window_extension_action` for `feature_id`, `extension_id`, `action_id` and to
`window_extension_submit` for `feature_id`, `extension_id`, `input_id`, `text`.

## Authoring Settings and display pages

`WorkshopSettingsUi` extends the production Settings window. Use `settings`
for its normal categories and `design` for its **Display & Language** page
(`display`). Both surfaces can add pages to the Mod selector in the Settings
header. Discover existing page, control and setting IDs at runtime.

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `settings_ui.targets` | `surface`, optional `page`, `offset=0` | `pages`, paginated `controls` and `settings`, their totals, `next_offset` |
| `settings_ui.register_page` | `surface`, `id`, `title`, `tree?`, `placement="page"`, `target?`, `setting_ids?`, `host_setting_ids?` | `id`, `surface`, `generation` |
| `settings_ui.update_control` | `id`, `control_id`, `changes` | `id`, `surface`, `generation` |
| `settings_ui.register_override` | `surface`, `id`, `target`, `spec` | `id`, `surface`, `generation` |
| `settings_ui.open` | `id` | `id`, `surface`, `placement` |
| `settings_ui.unregister` | `id` | `id` |
| `settings_ui.list` | `offset=0` | Owner-scoped `entries`, `total`, `next_offset` |
| `settings_ui.host_get` | `surface`, `id` | The official setting's current `value`, type and constraints |
| `settings_ui.host_set` | `surface`, `id`, `value` | The normalized official setting snapshot after applying and saving |

Declare API `1.3.0`, the `host` capability and the events you handle. Add
`images` for embedded art. Use a compatible game build with Settings UI support
and the native click fixes. `page` adds a new page, `section` appends a block to the target page's scroll area, and
`replace` draws the Mod page in place of the official page under the same
navigation button. Set `target` to a native page ID for `section` and `replace`.
Declare a tree or at least one setting ID. Registering the same ID updates it.
`UpdateControl` patches an existing tree node while preserving its draft and
focus. The original page is restored when the replacement is removed or the
Mod is stopped. Competing overrides and replacements use ordered owner and
entry IDs.

Use `setting_ids` for values already declared with `settings.register`. The host
draws and saves switches, integer inputs and text inputs. `host_setting_ids`
draws real controls for cataloged official settings, including display scales,
language, audio, behavior, and reminder preferences. These controls and the
direct host settings operations use the normal settings application and save
transaction. The catalog reports which targets accept sections, page replacement,
cosmetic patches, or button action overrides. Redemption and destructive
confirmation pages are managed by the host.

For an official control, `spec` accepts supported combinations of `text`,
`tooltip`, `icon_asset`, `visible`, and `enabled`. An `action_id` on an
interceptable button routes subsequent clicks to the Mod. Discover compatible
fields from the target's control type. For example, `sfx_preview`,
`voice_preview`, and `haoqing_random` can route an action. Scaled presentation,
availability, and original handlers are restored when the override is removed.

Declare the event names in `WorkshopModDefinition.Events`. Events are delivered
to the owning Mod and carry scalar string fields. `settings_ui_action` contains
`surface`, `id`, `control_id`, `action_id`, and `generation`.
`settings_ui_submit` includes submitted `text`. `settings_ui_input` reports input
on controls that opt in with `notify_input`.
`settings_ui_changed` includes `setting_id`, `scope` (`mod` or `host`), and the
persisted `value` when a player commits a rendered setting. A rejected commit
restores the persisted value and fires `settings_ui_error` with `setting_id`,
`scope`, and `error`. Direct requests return through `host_result`.

Return these commands from `OnEvent`. Register settings during `mod_loaded`,
and wait for their successful `host_result` before opening the form. The complete
[Chess Club example](examples/managed-chess-club/README.md) demonstrates the
registration sequence and callbacks.

```csharp
WorkshopSettingsUi.RegisterSetting("declare-grid", "show_grid", "显示网格", true);
WorkshopSettingsUi.RegisterForm("add-form", "board_options", "棋盘选项", new[] { "show_grid" });
WorkshopSettingsUi.RegisterPage("redraw-display", "my_display", "显示与语言",
    new { id = "preview", type = "label", text = "棋社主题" },
    surface: WorkshopSettingsUi.Design, placement: WorkshopSettingsUi.Replace,
    target: "display", hostSettingIds: new[] { "interface_scale", "jiahao_scale", "locale" });
```

### Authored control trees

Each node has a unique `id` and a `type`. Widths and heights use authored
logical units and follow the host interface scale. A page accepts up to 100
nodes with a maximum depth of eight. Dimensions range from zero to 2048.
Images and canvases require positive width and height.

| Type | Additional fields |
| --- | --- |
| `column`, `row` | `children`, optional `align` (`start`, `center`, `end`) |
| `scroll` | Exactly one child in `children`, optional `follow` |
| `label`, `text` | `text`, optional `align` |
| `button` | `text`, optional `submit` naming an input node |
| `input` | Optional `placeholder`. Submitted text arrives in `settings_ui_submit` |
| `image` | `asset_id`, `width`, `height`, optional `fit` (`contain`, `cover`, `stretch`) |
| `canvas` | `width`, `height`, optional `background` and `primitives` |

Every type accepts `width`, `height`, `grow`, `tone`, `visible`, `enabled`,
and `notify_input`. Tones are `plain`, `muted`, `accent`, `primary`, and `title`.
A canvas accepts up to 512 primitives. Each primitive has a unique `id`, a
`kind`, `x`, and `y`. Rectangles add `w`, `h`, and `color`. Circles add `radius`
and `color`. Text adds `text` and `color`. Images add `w`, `h`, and `asset_id`.
Color strings use HTML hex notation. Declare image IDs through `WorkshopAsset`.

`UpdateControl` accepts the applicable fields from `text`, `placeholder`,
`visible`, `enabled`, `align`, `tone`, `asset_id`, `fit`, `primitives`, and
`background`. Use `RegisterPage` again to change tree structure or geometry.
Settings UI registrations share a limit of 16 entries per Mod and 64 across
running Mods. IDs belong to their owner. Remove an entry with `Remove`.

## Animated desktop pets

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `pet.register` | `id`, `name`, `idle`, `actions` | Pet summary |
| `pet.list` | Empty | `pets`, the owner's registered pet summaries |
| `pet.activate` | `id` | Pet summary |
| `pet.play` | `id`, `action_id` | `id`, `action_id` |
| `pet.restore` | Empty | `restored`. Restores the selected host character when this Mod owns the active pet |
| `pet.unregister` | `id` | `id`. Restores the host character if this pet is active |

Declare `host`, `images` and `pet`, and embed frames with `WorkshopAsset`.
`idle` is `{frames,durations_ms}`. Each entry of `actions` adds `id` to the
same structure. Frames contain embedded asset IDs. The idle clip loops and
actions return to idle. Clips support up to 16 equal-size frames and range
from 16 to 10000 milliseconds per frame, with a 120-second clip limit.
A Mod can register four pets and eight actions per pet, with a 16-million
decoded-pixel budget across its pets. Mode close and Mod disable restore the
original character selection. Register again when a new session loads.

<a id="desktop-pet-ui"></a>

## Desktop pet buttons, status panel, and nameplate

SDK 1.3 provides `WorkshopPetUi` to register quick buttons, status rows, and the
hover nameplate through one API. Declare `host` and subscribe to `host_result`.
Declare `images` for embedded art, whose IDs come from `WorkshopAsset`. Register
again during `mod_loaded` or `mode_start` for each new session.

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `pet_ui.register` | `surface`, `id`, `spec` | `surface`, `id`, `generation` |
| `pet_ui.unregister` | `surface`, `id` | `surface`, `id` |
| `pet_ui.list` | Optional `offset` | Owner-scoped `entries`, `total`, `next_offset` |
| `pet_ui.snapshot` | Empty | `current_haoyi`, `dollars_tenths`, `rank`, `rank_title`, `reward_countdown` |

| Surface | Spec and purpose |
| --- | --- |
| `quick_button` | Required `label`. Optional `tooltip`, `icon_asset`, `action_id`, and `enabled`. `action_id` defaults to the entry `id`, and `enabled` defaults to `true`. |
| `quick_button` with `target` | Changes an existing ordinary official button's presentation. Specify `target` and at least one of `tooltip` or `icon_asset`. The host controls its original action and enabled state. |
| `status_row` | Required `label` and `value`. Optional `icon_asset` and `accent`. Adds a display-only row to the status panel. |
| `nameplate` | At least one of `subtitle`, `title`, `logo_asset`, `background_asset`, or `accent`. `character_id` scopes it to the same Mod's active pet. A custom `title` requires `character_id`. The official rank remains visible. |

Official button targets are `dialogue`, `rain`, `sandevistan`,
`military_sandevistan`, `wulianghaozhu_domain`, and `fumo_yuhaozi_domain`.
The host handles locking, unlocking, and official button actions. A custom
button without an image uses the host's Workshop icon. Without a tooltip, it
uses its `label`. Buttons follow the official quick-button visibility setting,
actor lock, and display scale. More than eight custom buttons use fixed-layout
pagination.

Pressing an enabled custom button sends `pet_ui_action` to its owner with
`surface`, `id`, `action_id`, and `generation`. Labels, values, titles, and
subtitles allow 64 characters. Tooltips allow 160 characters. All are single
line. Accents accept `#RRGGBB` or `#RRGGBBAA`. The host validates embedded image
formats, dimensions, and decoded-pixel budgets. Failed updates retain the
previous entry.

IDs belong to their Mod and have separate namespaces for each surface.
Registering the same surface and ID updates the entry and returns a new
`generation`. `pet_ui.list` returns up to eight entries per page and may return
fewer for long definitions. Follow `next_offset` until it is `-1`.

A Mod may register 16 entries, with at most one nameplate. Running Mods share a
limit of 64 entries and six additional status rows. New status rows return
`status_row_quota` when full, while existing rows can still be updated. UI art
shares an 8 Mi decoded-pixel budget per Mod.

A nameplate with `character_id` appears only while its owner's matching SDK pet
is active and takes priority over a shared nameplate. Shared nameplates and
styles competing for an official button resolve by stable owner and entry ID
order. Disabling a Mod or closing its game mode removes its entries, restores
official presentation, and rejects stale clicks. An ordinary official character
uses its official rank plate when no custom style applies.

`pet_ui.snapshot` reads official player state. Dollar amounts use tenths.
`reward_countdown` contains `haoyi_seconds_remaining`, `haoyi_reward`,
`dollars_seconds_remaining`, and `dollars_reward_tenths`. A Mod may use these
snapshots to present its own status.

The [Desktop Chess Club example](examples/managed-desktop-club/README.md)
registers and updates menus, shortcuts, a status row, and a head badge.

## Host method patches

Declare `patches` and implement `IWorkshopMethodPatches` on the same entry
class as `IWorkshopMod`. Return named `WorkshopMethodPatch` declarations from
`DescribeMethodPatches`. In `PatchMethod`, return `WorkshopMethodOutcome.Pass`
or `WorkshopMethodOutcome.Set` with a complete replacement object. The context
contains detached `JsonElement` arguments and the current result.

| Method | Arguments | Result |
| --- | --- | --- |
| `blackjack.dealer_should_hit.v1` | `total`, `soft`, `stand_total`, `dealer_hits_soft_17` | `{value: bool}` |
| `blackjack.hand_payout.v1` | `outcome`, `wager`, `natural_numerator`, `natural_denominator` | `{value: integer}` from 0 to 2147483647 |
| `workshop.bubble_text.v1` | `text` | `{text: string}` up to 8192 UTF-8 bytes |

`Before` can replace the arguments. `Replace` can supply the result and skip
the original call. `After` can replace the result. Within each stage, the
host uses dependency order. Accepted replacements pass through to subsequent
patches. A malformed patch outcome or a callback failure disables that stage
for the instance, retaining the last valid value or the original return. The
two Blackjack methods are scoped to local tables opened via `games.start`.

| Operation | Arguments | Successful data |
| --- | --- | --- |
| `patches.catalog` | Empty | `methods`, `stages` |
| `patches.status` | Empty | `failures` belonging to this Mod, with `id`, `method`, `stage`, `error` |

<a id="workshop-dlc"></a>

## DLC requirements and optional features

The example below requires the Supporter DLC for the whole Mod and adds an optional feature for Zihan owners. Run the command from the SDK repository root with the compiled DLL and a cover image.

```sh
python3 package_workshop.py --dll DlcExample.dll --preview cover.png \
  --id dlc_example --title "DLC example" --output dlc_example_package \
  --required-dlc 5066260 --optional-dlc 5251570
```

| CLI flag | Integer array in `manifest.json` | Effect |
| --- | --- | --- |
| `--required-dlc` | `required_dlc_app_ids` | The host verifies every required license before loading the DLL. Losing a required license or the ability to verify it stops the Mod. |
| `--optional-dlc` | `optional_dlc_app_ids` | The Mod can load without this license. Keep the base experience available and gate the extra feature in your code. |

Repeat a flag for multiple IDs. Each ID can appear only once across both arrays. The packager omits empty arrays. The only supported IDs are `WorkshopDlc.Supporter` (5066260) and `WorkshopDlc.Zihan` (5251570). Publishing through a compatible game syncs only required IDs to Steam's DLC dependencies. Older game builds can reject manifests containing either field. Check the target build before making the item public.

Declare `WorkshopHost.ApiVersion16`, the `WorkshopCapabilities.Host` capability and `WorkshopEvents.HostResult` to query ownership. Use `WorkshopDlc.Query` at each game mode start or on `WorkshopEvents.ModLoaded` for a non-game-mode plugin. The result contains an integer `app_id` and a string `state`. An unsupported ID returns `invalid_arguments`. Subscribe to `WorkshopEvents.DlcChanged` (`dlc_changed`) for updates while running. Both `app_id` and `state` in the event fields are strings.

Enable the optional feature only for `owned`. A confirmed absence returns `missing`. If verification is unavailable, the host returns `unknown`. Never restore ownership from saved data. Unlocking the character in game is a separate requirement.

```csharp
using System;
using System.Collections.Generic;
using Jiahao.ModSdk;

public sealed class DlcExample : IWorkshopMod
{
    public WorkshopModDefinition Describe() => new(
        "dlc_example", "DLC example", "Optional Zihan content", true,
        new[] { WorkshopEvents.ModeStart, WorkshopEvents.ModeSelect,
                WorkshopEvents.HostResult, WorkshopEvents.DlcChanged },
        new[] { WorkshopCapabilities.Host }) { ApiVersion = WorkshopHost.ApiVersion16 };

    public IReadOnlyList<WorkshopCommand> OnEvent(WorkshopEvent ev)
    {
        if (ev.Name == WorkshopEvents.ModeStart)
            return new[] { WorkshopMode.SetText("Base mode"), WorkshopDlc.Query("zihan", WorkshopDlc.Zihan) };

        if (WorkshopHost.TryReadResult(ev, out var result) && result.RequestId == "zihan")
            return ShowMode(result.Ok && result.Data.GetProperty("state").GetString() == "owned");

        if (ev.Name == WorkshopEvents.DlcChanged && ev.Fields["app_id"] == "5251570")
            return ShowMode(ev.Fields["state"] == "owned");

        return Array.Empty<WorkshopCommand>();
    }

    private static WorkshopCommand[] ShowMode(bool owned) =>
        new[] { WorkshopMode.SetText(owned ? "Zihan bonus enabled" : "Base mode") };
}
```

## Workshop packages

Build a standalone plugin DLL and run `package_workshop.py` with `--dll`,
`--preview`, `--id`, `--title` and `--output` to produce a package folder.
Use the ID from `Describe()`. The folder contains the manifest, a preview
image and a single `content/plugin.dll`. After subscribing to the item in
Steam, launch a compatible game build with explicit local consent.

```text
-- --trusted-workshop-mods --workshop-item=ITEM_ID --workshop-sha256=DLL_SHA256
```

Use the exact plugin SHA-256 from a source you trust. The game checks the
installed item ID, manifest, DLL bytes and reported Mod identity. When the
subscription disappears or its pinned file changes, its running code is
withdrawn. A new DLL requires its matching new SHA-256. `--no-trusted-code`
starts without these DLLs, including those selected with a local absolute path.

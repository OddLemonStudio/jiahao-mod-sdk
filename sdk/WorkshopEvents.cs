namespace Jiahao.ModSdk;

/// <summary>在 WorkshopModDefinition.Events 中声明的宿主事件名称。</summary>
/// <remarks>事件仅在对应宿主路径发生且已声明订阅时送达。WorkshopEvent.Fields 的值均以字符串传递。</remarks>
public static class WorkshopEvents
{
    /// <summary>玩法启动时触发。Fields 为空。</summary>
    public const string ModeStart = "mode_start";

    /// <summary>玩家点击玩法选项或作者按钮时触发。Fields 包含 choice_id。</summary>
    public const string ModeSelect = "mode_select";

    /// <summary>玩家提交玩法输入框时触发。Fields 包含 input_id 和 text。</summary>
    public const string ModeSubmit = "mode_submit";

    /// <summary>玩法画布收到键盘输入时触发。Fields 包含 action、pressed、x 和 y。action 为按键名称。</summary>
    public const string ModeKey = "mode_key";

    /// <summary>玩法画布收到指针输入时触发。Fields 包含 action、pressed、x 和 y。坐标使用作者画布单位。</summary>
    public const string ModePointer = "mode_pointer";

    /// <summary>单次计时器到期时触发。Fields 包含 timer_id。</summary>
    public const string Timer = "timer";

    /// <summary>固定步长计时运行时触发。Fields 包含 delta 和 elapsed，单位为秒。</summary>
    public const string Tick = "tick";

    /// <summary>已有 AI 请求完成或失败时触发。Fields 包含 request_id、text 和 error。</summary>
    public const string AiResult = "ai_result";

    /// <summary>桌宠请求闲置对白时触发。常规触发路径的 Fields 包含 stage。</summary>
    public const string IdleDialogue = "idle_dialogue";

    /// <summary>桌宠请求对白时触发。常规触发路径的 Fields 包含 stage。</summary>
    public const string Dialogue = "dialogue";

    /// <summary>桌宠收到游戏开始触发时触发。常规触发路径的 Fields 包含 stage。</summary>
    public const string GameStart = "game_start";

    /// <summary>桌宠收到胜利触发时触发。常规触发路径的 Fields 包含 stage。</summary>
    public const string Victory = "victory";

    /// <summary>桌宠收到失败触发时触发。常规触发路径的 Fields 包含 stage。</summary>
    public const string Defeat = "defeat";

    /// <summary>桌宠收到互动触发时触发。常规触发路径的 Fields 包含 stage。</summary>
    public const string Interaction = "interaction";

    /// <summary>桌宠请求表演时触发。常规触发路径的 Fields 包含 stage。</summary>
    public const string Performance = "performance";

    /// <summary>正式专注计时完成时触发。Fields 包含 completed_sessions。</summary>
    public const string FocusCompleted = "focus_completed";

    /// <summary>非玩法插件加载后触发，适合注册菜单和界面。Fields 为空。</summary>
    public const string ModLoaded = "mod_loaded";

    /// <summary>宿主请求执行后触发。Fields 包含 request_id、operation、ok、error 和 data，使用 WorkshopHost.TryReadResult 读取。</summary>
    public const string HostResult = "host_result";

    /// <summary>玩家点击 Mod 独立窗口动作时触发。Fields 包含 window_id 和 action_id。</summary>
    public const string WindowAction = "window_action";

    /// <summary>Mod 独立窗口关闭时触发。Fields 包含 window_id 和 reason。</summary>
    public const string WindowClosed = "window_closed";

    /// <summary>独立画布窗口的画布大小或缩放发生变化。使用 WorkshopCanvasWindows.TryReadResized 读取。</summary>
    public const string CanvasWindowResized = "canvas_window_resized";

    /// <summary>独立窗口画布的鼠标按下或抬起。字段为 window_id、session_id、layout_revision、action、pressed、x、y。</summary>
    public const string CanvasWindowPointer = "canvas_window_pointer";

    /// <summary>独立画布窗口的计时事件。字段为 window_id、session_id、delta、elapsed，时间单位为秒。</summary>
    public const string CanvasWindowTick = "canvas_window_tick";

    /// <summary>独立画布窗口关闭。字段为 window_id、session_id、reason。</summary>
    public const string CanvasWindowClosed = "canvas_window_closed";

    /// <summary>开放的宿主配置组的实际值或状态发生变化。字段为 group，可用 WorkshopHostSettings.GetGroup 重读快照。</summary>
    public const string HostSettingsChanged = "host_settings_changed";

    /// <summary>官方 DLC 授权变化。字段为 app_id 和 state，取值为 owned、missing 或 unknown。需要 host 能力。</summary>
    public const string DlcChanged = "dlc_changed";

    /// <summary>玩家点击 Mod 菜单动作时触发。Fields 包含 action_id，菜单树动作还包含 menu_id。</summary>
    public const string MenuAction = "menu_action";

    /// <summary>已注册对白成功显示时触发。Fields 包含 id 和 character_id。</summary>
    public const string DialogueShown = "dialogue_shown";

    /// <summary>已注册内容表演被接受播放时触发。Fields 包含 id。</summary>
    public const string ActionPlayed = "action_played";

    /// <summary>当前 Mod 的任务完成时触发。Fields 包含 id。</summary>
    public const string TaskCompleted = "task_completed";

    /// <summary>当前 Mod 的任务到期提醒送达时触发。Fields 包含 id、title 和 due_unix。</summary>
    public const string ReminderDue = "reminder_due";

    /// <summary>当前 Mod 的挑战进度推进时触发。Fields 包含 id、progress 和 target。</summary>
    public const string ChallengeProgress = "challenge_progress";

    /// <summary>当前 Mod 的挑战达到目标时触发。Fields 包含 id。</summary>
    public const string ChallengeCompleted = "challenge_completed";

    /// <summary>进入当前 Mod 注册的活动时触发。Fields 包含 id。</summary>
    public const string ActivityEntered = "activity_entered";

    /// <summary>离开或切换当前 Mod 的活动时触发。Fields 包含 id。</summary>
    public const string ActivityLeft = "activity_left";

    /// <summary>玩家点击官方窗口内的 Mod 扩展按钮时触发。Fields 包含 feature_id、extension_id 和 action_id。</summary>
    public const string WindowExtensionAction = "window_extension_action";

    /// <summary>玩家提交官方窗口内的 Mod 扩展输入时触发。Fields 包含 feature_id、extension_id、input_id 和 text。</summary>
    public const string WindowExtensionSubmit = "window_extension_submit";

    /// <summary>玩家点击 Mod 设置页按钮或被接管的官方按钮时触发。Fields 包含 surface、id、control_id、action_id 和 generation。</summary>
    public const string SettingsUiAction = "settings_ui_action";

    /// <summary>玩家提交 Mod 设置页输入框时触发。Fields 包含 surface、id、control_id、text 和 generation。</summary>
    public const string SettingsUiSubmit = "settings_ui_submit";

    /// <summary>启用 notify_input 的设置控件收到输入时触发。Fields 包含 surface、id、control_id、generation 及本次键盘或指针输入字段。</summary>
    public const string SettingsUiInput = "settings_ui_input";

    /// <summary>界面提交的设置成功保存时触发。Fields 包含 surface、id、generation、setting_id、scope 和 value。</summary>
    public const string SettingsUiChanged = "settings_ui_changed";

    /// <summary>界面提交的设置被拒绝时触发。Fields 包含 surface、id、generation、setting_id、scope 和 error。</summary>
    public const string SettingsUiError = "settings_ui_error";

    /// <summary>玩家点击可用的 Mod 桌宠快捷按钮时触发。Fields 包含 surface、id、action_id 和 generation。</summary>
    public const string PetUiAction = "pet_ui_action";

}

/// <summary>在 WorkshopModDefinition.Capabilities 中声明的能力名称。</summary>
/// <remarks>能力声明决定插件可返回的命令种类。调用宿主领域方法时声明 Host。</remarks>
public static class WorkshopCapabilities
{
    /// <summary>允许创建玩法文本输入框。</summary>
    public const string Input = "input";

    /// <summary>允许请求桌宠显示气泡文本。</summary>
    public const string Bubble = "bubble";

    /// <summary>允许读写当前 Mod 的独立保存状态。</summary>
    public const string Storage = "storage";

    /// <summary>允许使用单次计时器和固定步长计时。</summary>
    public const string Timers = "timers";

    /// <summary>允许显示当前 Mod DLL 内声明的图片资源。</summary>
    public const string Images = "images";

    /// <summary>允许播放当前 Mod DLL 内声明的音频资源。</summary>
    public const string Audio = "audio";

    /// <summary>允许绘制玩法画布中的矩形、文字和图片。</summary>
    public const string Canvas = "canvas";

    /// <summary>允许使用已有 AI 请求、取消及对话展示命令。</summary>
    public const string Ai = "ai";

    /// <summary>允许为玩法页面选择宿主支持的主题。</summary>
    public const string Theme = "theme";

    /// <summary>允许调用具名宿主服务方法，并接收 HostResult 事件。</summary>
    public const string Host = "host";

    /// <summary>允许声明支持的宿主方法补丁。</summary>
    public const string Patches = "patches";

    /// <summary>声明插件使用作者桌宠功能。注册、切换等服务同时需要 Host 能力。</summary>
    public const string Pet = "pet";

}

using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Jiahao.ModSdk;

/// <summary>在宿主桌面层播放 Mod 的内嵌动画，或将动画绑定为官方领域演出。须声明 host 和 images。</summary>
public static class WorkshopDesktopEffects
{
    /// <summary>伏魔御豪子的演出绑定目标。</summary>
    public const string FumoYuhaoziDomain = "fumo_yuhaozi_domain";

    /// <summary>无量豪柱的演出绑定目标。</summary>
    public const string WulianghaozhuDomain = "wulianghaozhu_domain";

    /// <summary>在宿主执行请求时的鼠标位置开始播放一次动画。播放期间固定本次落点。</summary>
    public static WorkshopCommand PlayAtCursor(string requestId, string id, WorkshopDesktopEffectClip clip) =>
        WorkshopHost.Request(requestId, "desktop_effect.play", new { id, anchor = new { kind = "cursor" }, clip });

    /// <summary>在虚拟桌面的物理像素坐标播放一次动画。副屏坐标可以为负数。</summary>
    public static WorkshopCommand PlayAtDesktopPoint(string requestId, string id, int x, int y, WorkshopDesktopEffectClip clip) =>
        WorkshopHost.Request(requestId, "desktop_effect.play", new { id, anchor = new { kind = "desktop_point", x, y }, clip });

    /// <summary>停止当前 Mod 用 PlayAtCursor 或 PlayAtDesktopPoint 启动的指定播放。</summary>
    public static WorkshopCommand Stop(string requestId, string id) =>
        WorkshopHost.Request(requestId, "desktop_effect.stop", new { id });

    /// <summary>绑定指定领域的演出，从下一次官方触发生效。领域的生命周期始终由宿主管理。</summary>
    /// <remarks>在支持新锚点行为的宿主中，每次官方触发时普通层使用该招原版的桌宠锚点，
    /// 铺满层仍对齐领域范围中心；所需锚点或素材不可用时使用原版演出。</remarks>
    public static WorkshopCommand BindDomain(string requestId, string domain, WorkshopDesktopEffectClip clip) =>
        WorkshopHost.Request(requestId, "desktop_effect.bind_domain", new { domain, clip });

    /// <summary>释放当前 Mod 对指定领域的演出绑定，并回收该 Mod 在该领域播放的动画。</summary>
    public static WorkshopCommand UnbindDomain(string requestId, string domain) =>
        WorkshopHost.Request(requestId, "desktop_effect.unbind_domain", new { domain });
}

/// <summary>有限时长的动画。图层按列表顺序从后往前绘制。</summary>
public sealed record WorkshopDesktopEffectClip(int DurationMs, IReadOnlyList<WorkshopDesktopEffectLayer> Layers);

/// <summary>在 StartMs 开始播放序列帧。最后一帧保留到整个动画结束，关键帧可用来淡出。</summary>
/// <param name="Frames">当前 Mod 声明的透明 PNG 帧及其各自的时长。</param>
/// <param name="StartMs">相对动画开始的延迟，单位为毫秒。</param>
/// <param name="Keys">相对本层开始的变换关键帧。省略时使用默认变换。</param>
/// <param name="CoverBounds">设为 true 时由宿主以领域范围中心等比铺满，适用于独立黑幕层。黑幕关键帧保持 X=0、Y=0、Scale=1，只改变 Opacity。</param>
public sealed record WorkshopDesktopEffectLayer(
    IReadOnlyList<WorkshopDesktopEffectFrame> Frames,
    int StartMs = 0,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] IReadOnlyList<WorkshopDesktopEffectKeyframe>? Keys = null,
    bool CoverBounds = false);

/// <summary>引用一个通过 WorkshopAsset 声明的 PNG。DurationMs 是该帧的时长。</summary>
public sealed record WorkshopDesktopEffectFrame(string AssetId, int DurationMs);

/// <summary>某个时间点的完整变换。X 和 Y 是相对锚点的逻辑像素偏移，Opacity 的范围为 0–1。</summary>
public sealed record WorkshopDesktopEffectKeyframe(int TimeMs, double X = 0, double Y = 0, double Scale = 1, double Opacity = 1);

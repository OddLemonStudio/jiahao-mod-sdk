using System.Globalization;
using Jiahao.ModSdk;

namespace Jiahao.Example;

public sealed class DlcStatusMod : IWorkshopMod
{
    private const string RequestId = "zihan_status";

    public WorkshopModDefinition Describe() => new(
        "dlc_status", "DLC 授权示例", "查看子涵 DLC 的当前授权状态。", true,
        new[] { WorkshopEvents.ModeStart, WorkshopEvents.ModeSelect, WorkshopEvents.HostResult, WorkshopEvents.DlcChanged },
        new[] { WorkshopCapabilities.Host })
    {
        ApiVersion = WorkshopHost.ApiVersion16
    };

    public IReadOnlyList<WorkshopCommand> OnEvent(WorkshopEvent ev)
    {
        if (ev.Name == WorkshopEvents.ModeStart || ev.Name == WorkshopEvents.ModeSelect)
            return new[] { WorkshopMode.SetText("正在查询子涵 DLC…"), WorkshopDlc.Query(RequestId, WorkshopDlc.Zihan) };

        if (WorkshopHost.TryReadResult(ev, out var result) && result.RequestId == RequestId)
            return ShowStatus(result.Ok ? result.Data.GetProperty("state").GetString() : "unknown");

        if (ev.Name == WorkshopEvents.DlcChanged
            && ev.Fields["app_id"] == WorkshopDlc.Zihan.ToString(CultureInfo.InvariantCulture))
            return ShowStatus(ev.Fields["state"]);

        return Array.Empty<WorkshopCommand>();
    }

    private static WorkshopCommand[] ShowStatus(string? state) => new[]
    {
        WorkshopMode.ShowPage("status", "DLC 授权示例"),
        WorkshopMode.SetText(state switch
        {
            "owned" => "已拥有子涵 DLC。角色解锁进度需在游戏内查看。",
            "missing" => "未拥有子涵 DLC。基础内容仍可使用。",
            _ => "暂时无法验证子涵 DLC。基础内容仍可使用。"
        }),
        WorkshopMode.AddChoice("refresh", "重新查询")
    };
}

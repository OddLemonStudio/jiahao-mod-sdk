namespace Jiahao.ModSdk;

/// <summary>查询嘉豪官方 DLC 的授权。游戏内角色解锁条件单独判断。</summary>
public static class WorkshopDlc
{
    /// <summary>子涵 DLC 的 Steam App ID。</summary>
    public const int Zihan = 5251570;

    /// <summary>支持者 DLC 的 Steam App ID。</summary>
    public const int Supporter = 5066260;

    /// <summary>查询当前授权状态。可订阅 <see cref="WorkshopEvents.DlcChanged"/> 获取后续变化。</summary>
    /// <param name="requestId">本批内唯一，用于关联回调。</param>
    /// <param name="appId">嘉豪官方 DLC 的 Steam App ID。</param>
    /// <returns>请求命令。成功回调含 app_id 和 state。仅 owned 表示已确认授权，missing 表示未拥有，unknown 表示暂时无法验证。</returns>
    public static WorkshopCommand Query(string requestId, int appId) =>
        WorkshopHost.Request(requestId, "dlc.query", new { appId });
}

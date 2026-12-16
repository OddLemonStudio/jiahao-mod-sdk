using System;
using System.ComponentModel;
using System.Text.Json;

namespace Jiahao.ModSdk;

/// <summary>请求游戏服务。宿主会在后续帧返回结果。</summary>
public static class WorkshopHost
{
    /// <summary>使用 1.4 新增具名方法的 Mod 应在 Describe 中声明此最低版本。</summary>
    public const string TypedApiVersion = "1.4.0";

    /// <summary>独立画布窗口、特效实例、桌面动画与领域演出、宿主配置组接口要求的最低宿主 API 版本。</summary>
    public const string ApiVersion15 = "1.5.0";

    /// <summary>官方 DLC 授权查询与变更通知要求的最低宿主 API 版本。</summary>
    public const string ApiVersion16 = "1.6.0";

    public const string Capability = "host";
    public const string ResultEvent = "host_result";
    public const string LoadedEvent = "mod_loaded";

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower
    };

    /// <summary>通过操作名创建无参数的宿主请求。</summary>
    /// <param name="requestId">用于匹配结果的 ID。同批命令中须唯一。</param>
    /// <param name="operation">宿主操作名，可用 <see cref="ListOperations"/> 查询。</param>
    /// <returns>从 <see cref="IWorkshopMod.OnEvent"/> 返回的命令。</returns>
    [EditorBrowsable(EditorBrowsableState.Never)]
    public static WorkshopCommand Request(string requestId, string operation) =>
        Request(requestId, operation, new { });

    /// <summary>通过操作名创建带参数的宿主请求。</summary>
    /// <typeparam name="T">可序列化为 JSON 对象的参数类型。</typeparam>
    /// <param name="requestId">用于匹配结果的 ID。同批命令中须唯一。</param>
    /// <param name="operation">宿主操作名。</param>
    /// <param name="arguments">字段符合宿主协议的对象，属性名转为 snake_case。</param>
    /// <returns>从 <see cref="IWorkshopMod.OnEvent"/> 返回的命令。</returns>
    [EditorBrowsable(EditorBrowsableState.Never)]
    public static WorkshopCommand Request<T>(string requestId, string operation, T arguments) =>
        new("host_request", requestId, JsonSerializer.Serialize(new { operation, arguments }, JsonOptions));

    /// <summary>查询当前游戏版本支持的宿主操作，按名称排序。</summary>
    /// <param name="requestId">本批内唯一，用于关联回调。</param>
    /// <returns>请求命令。成功回调的 <c>operations</c> 为操作名称列表。</returns>
    public static WorkshopCommand ListOperations(string requestId) =>
        Request(requestId, "mod.operations");

    /// <summary>检查当前宿主是否识别指定操作。</summary>
    /// <param name="requestId">本批内唯一，用于关联回调。</param>
    /// <param name="operation">要检查的宿主操作名，例如 <c>pet_ui.snapshot</c>。</param>
    /// <returns>请求命令。成功回调含 <c>operation</c> 和布尔值 <c>supported</c>。</returns>
    public static WorkshopCommand CheckOperation(string requestId, string operation) =>
        Request(requestId, "mod.validate_request", new { operation });

    /// <summary>读取游戏宿主的 API 版本、当前语言、界面缩放和平台。</summary>
    /// <param name="requestId">本批内唯一，用于关联回调。</param>
    /// <returns>请求命令。成功回调含 <c>api_version</c>、<c>locale</c>、<c>interface_scale</c> 和 <c>platform</c>。</returns>
    public static WorkshopCommand GetEnvironment(string requestId) =>
        Request(requestId, "host.environment");

    /// <summary>读取本 Mod 截至本次请求前的调用统计。</summary>
    /// <param name="requestId">本批内唯一，用于关联回调。</param>
    /// <returns>请求命令。成功回调含请求数 <c>requests</c>、失败数 <c>failures</c> 和上次耗时 <c>last_duration_us</c>（微秒）。</returns>
    public static WorkshopCommand GetMetrics(string requestId) =>
        Request(requestId, "metrics.snapshot");

    /// <summary>尝试从 <c>host_result</c> 事件中读取请求结果。</summary>
    /// <param name="event">宿主传给 OnEvent 的事件。</param>
    /// <param name="result">识别成功时填充结果，失败时为默认值。</param>
    /// <returns>事件符合宿主结果格式时为 true。操作是否成功见 <see cref="WorkshopHostResult.Ok"/>。</returns>
    public static bool TryReadResult(WorkshopEvent @event, out WorkshopHostResult result)
    {
        result = default;
        if (@event.Name != ResultEvent
            || !@event.Fields.TryGetValue("request_id", out var requestId)
            || !@event.Fields.TryGetValue("operation", out var operation)
            || !@event.Fields.TryGetValue("ok", out var ok) || ok is not ("true" or "false")
            || !@event.Fields.TryGetValue("error", out var error)
            || !@event.Fields.TryGetValue("data", out var json)) return false;
        try
        {
            using var parsed = JsonDocument.Parse(json);
            if (parsed.RootElement.ValueKind != JsonValueKind.Object) return false;
            result = new(requestId, operation, ok == "true", error, parsed.RootElement.Clone());
            return true;
        }
        catch (JsonException) { return false; }
    }
}

/// <summary>游戏执行请求后发回的结果。</summary>
/// <param name="RequestId">发起请求时的关联 ID。</param>
/// <param name="Operation">宿主执行的操作名。</param>
/// <param name="Ok">请求执行成功时为 true。</param>
/// <param name="Error">失败时的宿主错误码。</param>
/// <param name="Data">该操作的成功结果对象。失败时为空对象。</param>
public readonly record struct WorkshopHostResult(string RequestId, string Operation, bool Ok, string Error, JsonElement Data);

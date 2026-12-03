using System;

namespace Jiahao.ModSdk;

/// <summary>社区物品的用途。物品定义属于当前 Mod。</summary>
public enum WorkshopItemType
{
    /// <summary>普通收藏品。</summary>
    Collectible,
    /// <summary>可赠送并获得豪逸奖励的礼物。</summary>
    Gift
}

/// <summary>社区股票委托方向。</summary>
public enum WorkshopStockSide
{
    /// <summary>使用社区资金买入。</summary>
    Buy,
    /// <summary>卖出社区账户中的持仓。</summary>
    Sell
}

/// <summary>读取和结算当前 Mod 独立保存的社区档案。</summary>
public static class WorkshopProfile
{
    /// <summary>读取社区资金、豪逸、股票持仓和档案修订号。</summary>
    /// <param name="requestId">本次请求的关联 ID，用于匹配后续 host_result。</param>
    /// <returns>请求命令。host_result 的 Data 包含 dollars_tenths、current_haoyi、peak_haoyi、stock_holdings 和 revision。</returns>
    public static WorkshopCommand Read(string requestId) =>
        WorkshopHost.Request(requestId, "profile.read");

    /// <summary>分页读取社区档案的交易历史，每次最多 12 条。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <param name="offset">从零开始的记录偏移，范围为 0 至 1000000，默认为 0。</param>
    /// <returns>请求命令。host_result 的 Data 包含 records、count 和 net_tenths。</returns>
    public static WorkshopCommand History(string requestId, int offset = 0) =>
        WorkshopHost.Request(requestId, "profile.history", new { offset });

    /// <summary>给当前 Mod 的社区账户增加资金。</summary>
    /// <param name="requestId">本次请求的关联 ID，独立于业务事务 ID。</param>
    /// <param name="amountTenths">入账金额，以十分之一刀乐为单位，范围为 1 至 9999999。</param>
    /// <param name="transactionId">用于重试去重的稳定业务 ID，1 至 64 个小写字母、数字、点、下划线或短横线，首字符为字母或数字。默认空字符串，由宿主生成。</param>
    /// <returns>请求命令。host_result 的 Data 是事务回执，包含 success、reason、transaction_id 及资金变更。</returns>
    public static WorkshopCommand Credit(string requestId, int amountTenths, string transactionId = "") =>
        WorkshopHost.Request(requestId, "profile.credit", new { amount_tenths = amountTenths, request_id = transactionId });

    /// <summary>从当前 Mod 的社区账户扣除资金，余额不足时由宿主拒绝。</summary>
    /// <param name="requestId">本次请求的关联 ID，独立于业务事务 ID。</param>
    /// <param name="amountTenths">支出金额，以十分之一刀乐为单位，范围为 1 至 9999999。</param>
    /// <param name="transactionId">重试同一业务时复用的事务 ID，语法同 Credit 的 transactionId。默认空字符串，由宿主生成。</param>
    /// <returns>请求命令。host_result 的 Data 是事务回执，包含 success、reason、transaction_id 及资金变更。</returns>
    public static WorkshopCommand Spend(string requestId, int amountTenths, string transactionId = "") =>
        WorkshopHost.Request(requestId, "profile.spend", new { amount_tenths = amountTenths, request_id = transactionId });
}

/// <summary>定义和管理当前 Mod 的社区物品及持有数量。</summary>
public static class WorkshopInventory
{
    /// <summary>持久注册物品定义。相同 ID 的定义须保持一致，最多注册 64 种物品。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <param name="id">Mod 内的物品 ID，1 至 64 个小写字母、数字、点、下划线或短横线，首字符为字母或数字。</param>
    /// <param name="name">物品显示名称，非空且最多 96 个字符。</param>
    /// <param name="description">物品描述，最多 500 个字符，默认为空字符串。</param>
    /// <param name="itemType">物品用途，默认为普通收藏品。</param>
    /// <param name="stackLimit">堆叠上限，范围为 1 至 999，默认为 99。礼物须大于 1。</param>
    /// <param name="haoyiReward">每份礼物的豪逸奖励，范围为 0 至 999999，默认为 0。</param>
    /// <returns>请求命令。host_result 的 Data 包含带 sdk 命名空间的 id 和输入的 local_id。</returns>
    public static WorkshopCommand Register(
        string requestId, string id, string name, string description = "",
        WorkshopItemType itemType = WorkshopItemType.Collectible, int stackLimit = 99, int haoyiReward = 0) =>
        WorkshopHost.Request(requestId, "inventory.register", new
        {
            id, name, description,
            type = itemType switch
            {
                WorkshopItemType.Collectible => "collectible",
                WorkshopItemType.Gift => "gift",
                _ => throw new ArgumentOutOfRangeException(nameof(itemType))
            },
            stack_limit = stackLimit,
            haoyi_reward = haoyiReward
        });

    /// <summary>分页读取社区背包，每页最多 12 项，并包含物品数量。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <param name="offset">从零开始的偏移，范围为 0 至 1000000，默认为 0。继续分页时使用上次结果的 next_offset。</param>
    /// <returns>请求命令。host_result 的 Data 包含 items、count、offset 和 next_offset。</returns>
    public static WorkshopCommand List(string requestId, int offset = 0) =>
        WorkshopHost.Request(requestId, "inventory.list", new { offset });

    /// <summary>向社区背包发放已注册的物品，受物品堆叠上限约束。</summary>
    /// <param name="requestId">本次请求的关联 ID，独立于业务事务 ID。</param>
    /// <param name="itemId">注册时使用的 Mod 本地物品 ID。</param>
    /// <param name="quantity">发放数量，范围为 1 至 999，默认为 1。唯一物品每次只能发放 1 个。</param>
    /// <param name="transactionId">重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。</param>
    /// <returns>请求命令。host_result 的 Data 是包含物品变更的事务回执。</returns>
    public static WorkshopCommand Grant(string requestId, string itemId, int quantity = 1, string transactionId = "") =>
        WorkshopHost.Request(requestId, "inventory.grant", new { item_id = itemId, quantity, request_id = transactionId });

    /// <summary>从社区背包消耗可堆叠物品，数量不足时由宿主拒绝。</summary>
    /// <param name="requestId">本次请求的关联 ID，独立于业务事务 ID。</param>
    /// <param name="itemId">注册时使用的 Mod 本地物品 ID，物品堆叠上限须大于 1。</param>
    /// <param name="quantity">消耗数量，范围为 1 至 999，默认为 1。</param>
    /// <param name="transactionId">重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。</param>
    /// <returns>请求命令。host_result 的 Data 是包含物品变更的事务回执。</returns>
    public static WorkshopCommand Consume(string requestId, string itemId, int quantity = 1, string transactionId = "") =>
        WorkshopHost.Request(requestId, "inventory.consume", new { item_id = itemId, quantity, request_id = transactionId });
}

/// <summary>定义和购买当前 Mod 的社区商店商品。</summary>
public static class WorkshopShop
{
    /// <summary>持久注册商品。其物品须已注册，相同 ID 的定义须保持一致，最多注册 64 个商品。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <param name="id">Mod 内商品 ID，语法同 WorkshopInventory.Register 的 id。</param>
    /// <param name="itemId">已注册物品的 Mod 本地 ID。</param>
    /// <param name="priceTenths">每份商品的售价，以十分之一刀乐为单位，范围为 0 至 9999999。</param>
    /// <param name="quantity">一份商品内的物品数量，范围为 1 至 999，默认为 1。</param>
    /// <returns>请求命令。host_result 的 Data 包含带 sdk 命名空间的商品 id 和输入的 local_id。</returns>
    public static WorkshopCommand Register(string requestId, string id, string itemId, int priceTenths, int quantity = 1) =>
        WorkshopHost.Request(requestId, "shop.register", new { id, item_id = itemId, price_tenths = priceTenths, quantity });

    /// <summary>分页读取社区商店商品、价格、锁定原因和可购买数量，每页最多 12 项。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <param name="offset">从零开始的偏移，范围为 0 至 1000000，默认为 0。继续分页时使用 next_offset。</param>
    /// <returns>请求命令。host_result 的 Data 包含 offers、count、offset 和 next_offset。</returns>
    public static WorkshopCommand List(string requestId, int offset = 0) =>
        WorkshopHost.Request(requestId, "shop.list", new { offset });

    /// <summary>使用社区资金购买指定商品，宿主统一结算资金、背包和奖励。</summary>
    /// <param name="requestId">本次请求的关联 ID，独立于业务事务 ID。</param>
    /// <param name="offerId">注册商品时使用的 Mod 本地商品 ID。</param>
    /// <param name="quantity">购买份数，范围为 1 至 99，默认为 1。实际获得物品数量为份数乘以商品内数量。</param>
    /// <param name="transactionId">重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。</param>
    /// <returns>请求命令。host_result 的 Data 是包含资金、背包和奖励变更的事务回执。</returns>
    public static WorkshopCommand Purchase(string requestId, string offerId, int quantity = 1, string transactionId = "") =>
        WorkshopHost.Request(requestId, "shop.purchase", new { offer_id = offerId, quantity, request_id = transactionId });
}

/// <summary>使用当前 Mod 社区背包内的礼物结算送礼奖励。</summary>
public static class WorkshopGifts
{
    /// <summary>赠送已注册的礼物，消耗社区库存并发放对应的社区豪逸奖励。</summary>
    /// <param name="requestId">本次请求的关联 ID，独立于业务事务 ID。</param>
    /// <param name="itemId">已注册为 Gift 的 Mod 本地物品 ID。</param>
    /// <param name="quantity">赠送数量，范围为 1 至 999，默认为 1。</param>
    /// <param name="transactionId">重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。</param>
    /// <returns>请求命令。host_result 的 Data 是包含库存和豪逸奖励变更的事务回执。</returns>
    public static WorkshopCommand Give(string requestId, string itemId, int quantity = 1, string transactionId = "") =>
        WorkshopHost.Request(requestId, "gift.give", new { item_id = itemId, quantity, request_id = transactionId });
}

/// <summary>查询和结算当前 Mod 的社区工作活动。</summary>
public static class WorkshopWork
{
    /// <summary>查询社区工作是否可开始以及剩余冷却所需的时间信息。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <returns>请求命令。host_result 的 Data 包含 dollars_tenths、cooldown_until、now_unix 和 available，时间均为 Unix 秒。</returns>
    public static WorkshopCommand Status(string requestId) =>
        WorkshopHost.Request(requestId, "work.status");

    /// <summary>使用社区资金投入一次工作，并按宿主工作规则结算。</summary>
    /// <param name="requestId">本次请求的关联 ID，独立于业务事务 ID。</param>
    /// <param name="stakeTenths">投入金额，以十分之一刀乐为单位，范围为 1 至 9999999。</param>
    /// <param name="transactionId">重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。</param>
    /// <returns>请求命令。host_result 的 Data 是包含工作结果与资金变更的事务回执。</returns>
    public static WorkshopCommand Start(string requestId, int stakeTenths, string transactionId = "") =>
        WorkshopHost.Request(requestId, "work.start", new { stake_tenths = stakeTenths, request_id = transactionId });
}

/// <summary>读取历史行情并使用当前 Mod 的社区资金和持仓进行股票交易。</summary>
public static class WorkshopStocks
{
    /// <summary>读取宿主支持的股票 ID 目录。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <returns>请求命令。host_result 的 Data 包含 stock_ids。</returns>
    public static WorkshopCommand List(string requestId) =>
        WorkshopHost.Request(requestId, "stocks.list");

    /// <summary>分页读取指定股票的历史 K 线。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <param name="stockId">List 返回的股票 ID。</param>
    /// <param name="offset">第一根 K 线的从零开始的偏移，范围为 0 至 count 减 1，默认为 0。</param>
    /// <param name="limit">本次读取的 K 线数量，范围为 1 至 12，默认为 12。</param>
    /// <returns>请求命令。host_result 的 Data 包含 candles、count 和 dataset_id。价格字段以美分计，timestamp_unix 以 Unix 秒计。</returns>
    public static WorkshopCommand History(string requestId, string stockId, int offset = 0, int limit = 12) =>
        WorkshopHost.Request(requestId, "stocks.history", new { stock_id = stockId, offset, limit });

    /// <summary>读取当前 Mod 的社区资金、豪逸、持仓和档案修订号。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <returns>请求命令。host_result 的 Data 包含 dollars_tenths、current_haoyi、peak_haoyi、stock_holdings 和 revision。</returns>
    public static WorkshopCommand Account(string requestId) =>
        WorkshopHost.Request(requestId, "stocks.account");

    /// <summary>读取当前社区账户可执行的股票买卖报价，宿主校验资金或持仓。</summary>
    /// <param name="requestId">本次请求的关联 ID。</param>
    /// <param name="stockId">List 返回的股票 ID。</param>
    /// <param name="quantity">买卖股数，范围为 1 至 999999，默认为 1。</param>
    /// <param name="side">买卖方向，默认为买入。</param>
    /// <returns>请求命令。host_result 的 Data 包含市场修订号、报价修订号、价格、费用及预期资金和持仓变更。价格以美分计，fee_tenths 和 settlement_tenths 以十分之一刀乐计。</returns>
    public static WorkshopCommand Quote(string requestId, string stockId, int quantity = 1, WorkshopStockSide side = WorkshopStockSide.Buy) =>
        WorkshopHost.Request(requestId, "stocks.quote", new { stock_id = stockId, quantity, side = SideValue(side) });

    /// <summary>以宿主执行时的最新报价提交股票买卖，并统一结算社区账户。</summary>
    /// <param name="requestId">本次请求的关联 ID，独立于业务事务 ID。</param>
    /// <param name="stockId">List 返回的股票 ID。</param>
    /// <param name="quantity">买卖股数，范围为 1 至 999999，默认为 1。</param>
    /// <param name="side">买卖方向，默认为买入。</param>
    /// <param name="transactionId">重试同一业务时复用的事务 ID，语法同 WorkshopProfile.Credit 的 transactionId。默认空字符串，由宿主生成。</param>
    /// <returns>请求命令。host_result 的 Data 是包含资金和持仓变更、价格与修订号的成交事务回执。</returns>
    public static WorkshopCommand Order(
        string requestId, string stockId, int quantity = 1,
        WorkshopStockSide side = WorkshopStockSide.Buy, string transactionId = "") =>
        WorkshopHost.Request(requestId, "stocks.order", new { stock_id = stockId, quantity, side = SideValue(side), request_id = transactionId });

    private static string SideValue(WorkshopStockSide side) => side switch
    {
        WorkshopStockSide.Buy => "buy",
        WorkshopStockSide.Sell => "sell",
        _ => throw new ArgumentOutOfRangeException(nameof(side))
    };
}

# 54 · 复用空桶结果需要观察什么

[报告](README.md) · [独立服脚本](Cache54.java) · [采集与复算](../../tools/cache54.py) · [测试](../../tools/test_cache54.py)

## 证据范围

[第 52 轮](../52/README.md)实测空木桶每刻触发 27 次模拟。这里在相同版本的真实独立服里单独调用该版本的 [VanillaInventoryCodeHooks.extractHook](https://github.com/neoforged/NeoForge/blob/751c990308cb2002327d4dd473d029d47dd90528/src/main/java/net/neoforged/neoforge/items/VanillaInventoryCodeHooks.java#L40-L67)，采取影子判断。宿主完成每次实际转移。实验不阻止一次应发生的抽取，不测 MSPT。

[NeoForge 1.21.1 能力文档](https://docs.neoforged.net/docs/1.21.1/inventories/capabilities/#block-capability-invalidation)要求能力出现、消失或失效时通知缓存。检查 [BlockCapabilityCache](https://github.com/neoforged/NeoForge/blob/751c990308cb2002327d4dd473d029d47dd90528/src/main/java/net/neoforged/neoforge/capabilities/BlockCapabilityCache.java#L35-L65)提供的失效监听器与返回对象身份。被测假说是可否把该通知扩用到抽取结果。对照 [Lithium 1.21.1 的库存变化检查](https://github.com/CaffeineMC/lithium/blob/4fe343603cc0108a8125c5fbdfebe4124ea5988b/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/HopperBlockEntityMixin.java#L150-L275)，该实现另用库存变化信息。本轮没有运行 Lithium，未复用其实现。

## 两次请求之间

相同[快照](../01/results/snapshot.zip)分别启动两个 JVM。每进程第 40 刻安装 20 组原版漏斗和上木桶。在漏斗侧面放红石块，使正常回调不参与转移。每次观测前验证锁定状态与漏斗库存为空。实验在主线程的 `ServerTickEvent.Pre` 中直接调用吸取钩子，绕过自然冷却与启用判断。这个选择让两次查询可以在同一刻内完成，不代表锁住的原版漏斗会自行吸取。

1. 第 41 刻向下查询每个木桶的物品能力，保存返回对象和 27 个槽引用，建立失效监听。验证为精确的原版木桶和 `InvWrapper`，无其他处理器。第一次调用实际钩子，要求返回 false 且没有物品转移。清零监听计数。
2. 立即施加一次操作。每种操作做两个互不干扰的副本，第二次请求分别在第 41、42 刻发起。均检查原能力是否失效、能力与木桶是否仍是原对象、槽引用是否全部相同、首尾格内容、待解包战利品表为空。计算当前 27 位掩码，每个不等于 `ItemStack.EMPTY` 单例的槽引用置一位。没有木桶时另记 −1。
3. 调用真实钩子，记录三种结果。true 表示已移动，false 表示由该能力处理但未移动，null 表示转交后续逻辑。检查漏斗取到的物品、木桶剩余物品及槽位。首尾以外所有格保持空。所有用例分别与独立预期比对，两个进程逐字段复核。

| 操作 | 初始及中间写入 | 检验点 |
|---|---|---|
| unchanged | 普通空桶，没有写入 | 负对照 |
| first / last | 对 0 或 26 格直接调用 setItem | 末格能否及时看见 |
| dirty | 写末格后显式 setChanged | 脏标记是否足以触发能力失效 |
| handler | 用缓存的处理器向末格插入一件 | 正式接口写入是否失效 |
| alias_control / grow | 初始把一件圆石放入末格，从原引用减一至零。第一次失败后仅 grow 案例从同一引用加回一件 | 空栈是否一定为单例，引用相同是否保证内容相同 |
| replace / detach | 拆掉桶，前者原位放新桶并写末格，后者保持空气 | 缓存生命周期，false 与 null 的差异 |
| two | 先向末格放圆石，再向首格放石头 | 首格优先，末格仍在 |

`grow` 是对可变引用的边界测试，没有额外调用 setChanged。是否持久化这个改动不在此次结论中。玩家操作或模组读写的完整范围未覆盖。没有通过读取密封战利品容器绕过正常解包。

## 五种判断

记录共同的真实读取，再离线问每种策略是否会沿用上次的 false。若不沿用，策略执行宿主原路径。错误定义为沿用 false 后与真实结果不同。三种复用条件分别是能力对象相同、没有失效通知、能力和木桶及全部槽引用相同。两个当次检查分别使用当前 `isEmpty()` 及当前掩码为零。掩码在此由完整逐槽读取算出，尚未证明增量维护安全或更快。失效回调里只累计计数，不查询世界。

## 复现

[环境和依赖](../48/method.md)沿用 Minecraft 1.21.1、NeoForge 21.1.228、Java 21 和隔离服务端。保留未经改动的压机 A。测试不需要客户端。见[采集清单](runs/manifest.json)。离线在标签 `experiment-54` 的根目录以 Python 3.11 以上标准库运行。

```powershell
python -S -X utf8 tools/cache54.py experiments/54 --output .local/check54
python -S -X utf8 -m unittest discover -s tools -p "test_cache54*.py" -v
python -S -X utf8 tools/continuity.py --check
```

重新采集使用已有 EULA 的独立服和空缺输出目录。沿用第 48 轮的临时服务器启动器，固定动作直接写在 Cache54 中，不读取旧实验的动作表。

```powershell
python -S -X utf8 tools/cache54.py .local/new54 --collect --output .local/new54/results
```

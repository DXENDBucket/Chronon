# 52 · 如何区分漏斗吸取、逐槽模拟和计时开销

[结果](README.md) · [注入点](Hooks52.java) · [计数与计时](Pull52.java) · [采集](../../tools/hopper52_runs.py) · [复算](../../tools/hopper52_report.py) · [测试](../../tools/test_hopper52_report.py)

## 为什么先数路径

[第 51 轮](../51/README.md)里的空槽返回仍让 4,096 个真实漏斗逐刻运行。若上方是空木桶，主机到底会重做哪些工作？本轮保留原始压机 A，改变投料槽位。先证伪逐槽调用量预测，再看调用次数变化能否稳定传到整刻。

- NeoForge [21.1.228 的变更记录](https://maven.neoforged.net/releases/net/neoforged/neoforge/21.1.228/neoforge-21.1.228-changelog.txt)对应提交 751c9903。原版木桶由[默认能力注册](https://github.com/neoforged/NeoForge/blob/751c990308cb2002327d4dd473d029d47dd90528/src/main/java/net/neoforged/neoforge/capabilities/CapabilityHooks.java#L90-L100)提供 `InvWrapper`。[漏斗补丁](https://github.com/neoforged/NeoForge/blob/751c990308cb2002327d4dd473d029d47dd90528/patches/net/minecraft/world/level/block/entity/HopperBlockEntity.java.patch#L6-L19)先问 [extractHook](https://github.com/neoforged/NeoForge/blob/751c990308cb2002327d4dd473d029d47dd90528/src/main/java/net/neoforged/neoforge/items/VanillaInventoryCodeHooks.java#L40-L67)，只要找到了处理器，即便全空也可返回 false，只有 null 才继续寻找原版来源。[InvWrapper](https://github.com/neoforged/NeoForge/blob/751c990308cb2002327d4dd473d029d47dd90528/src/main/java/net/neoforged/neoforge/items/wrapper/InvWrapper.java#L112-L138)会查询当前格，模拟成功时返回副本，实际取出另算一次。
- [Lithium 0.15.4 的 1.21.1 实现](https://github.com/CaffeineMC/lithium/blob/4fe343603cc0108a8125c5fbdfebe4124ea5988b/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/HopperBlockEntityMixin.java#L150-L275)会核对库存修改次数以复用失败结果。[休眠条件](https://github.com/CaffeineMC/lithium/blob/4fe343603cc0108a8125c5fbdfebe4124ea5988b/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/HopperBlockEntityMixin.java#L709-L765)依赖能否跟踪变化。若本负载在能力路径返回，[定位原版来源的注入点](https://github.com/CaffeineMC/lithium/blob/4fe343603cc0108a8125c5fbdfebe4124ea5988b/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/HopperBlockEntityMixin.java#L65-L104)是否可达就值得先查。Lithium 未加载，不能据此推断它在整合包中的表现。未移植上述实现。

## 场景

[原始模组与场景](../49/method.md)，[环境重建](../48/method.md)。Windows 11、Core Ultra 7 255H、HotSpot 21.0.9、Minecraft 1.21.1、NeoForge 21.1.228、20 TPS、模拟与视距 6、同一超平坦[世界](../01/results/snapshot.zip)。每个新进程按相同次序布置 4,096 台压机、4,096 个启用漏斗、8,192 个原版木桶和 4,096 个供电红石块。主线程逐刻天然按先压机再漏斗的注册次序处理每条线。每段后检查每台身份、供电、启用状态、处理进度、上下桶每个格、输入和漏斗均已排空，取走成品。主计时覆盖 `tickServer` 正常执行和同步等待。建场、档位间装卸、审计、主动限速不计，脉冲投料在刻内。

| 阶段 | 预热 + 正式 | 输入 | 可验证的预期 |
|---|---|---|---|
| idle | 128 + 96 | 无 | 4,096 个空漏斗每刻都查上方空桶 |
| sparse | 64 + 96 | 64 台压机每台直接投 20 件 | 漏斗与上桶仍空，压机每 8 刻同步完工 |
| feed0 / feed26 | 每档 33 + 96 | 每 16 刻向每条线上桶第 0 或 26 槽放入一件，含预热 8 批 | 每档投 32,768 件，最后一批要在档内交付 |

每档从相对第 0 刻开始。脉冲当刻把原料移入漏斗，8 刻后从漏斗推出，压机下一刻开始推进，在第 16 刻完工。推入压机当刻漏斗仍可查上桶。每次转移后进入 8 刻冷却。第 128 刻只排空。每个正式期 96 刻包含 5 个再次投料刻、6 个推出刻、84 个冷却刻和一个收尾刻。当次投料和上批完工可以同刻发生。把 5 个投料刻的输入与 6 个完工刻的输出直接相减会漏掉跨预热边界的在制品。

## 三种进程

- C 单独启用计数，记录漏斗入口、吸取、原版来源查找、每次吸取内 `InvWrapper.extractItem` 模拟与实际调用、非空模拟结果、成功移动次数。检查包装器和底层木桶的精确类型、请求一件、槽序从零连续递增、实际取物等于上一次模拟槽位。所有字段都逐刻与模型核对。这里测量的是被调用的 Java 语义，未推算机器指令数。
- L 保留逐刻总时与方块实体段，未注入漏斗计数或时钟。T 在每次 `suckInItems` 入口和返回附近读时钟，另读相邻两次时钟作为参考。两者用相同的刻外记录逻辑。T 的墙钟包含全部观测开销。吸取时段包括能力查找、模拟、可能的取出和提交以及期间的停顿，不含其余漏斗工作。相邻读数和 L、T 整刻差都不能作为精确的扣除数。
- 四组 L、T 进程先后为 LT、TL、TL、LT。每组内装料槽位顺序一致，各有两组先 0、两组先 26。正式比较只在同一进程内比较两档。单个进程中两档所处的世界刻号、保存、GC 与历史无法相同。计时诊断不参与 L 的性能排名。逐组报告含最近秩分位数、主线程 CPU 与分配、刻末堆峰值、首尾任务队列、完成量和按 50 ms 预算从零累计并逐刻归零下限的超时余额。每档含预热的实际收支另列。未测试长期容量。

## 事后增加的局部对照

前两组 L 中，两种投料槽位在冷却刻也有毫秒级差距。为检查整段快慢变化，在查看这两组后补算[相邻三刻](local.csv)。每档只取正式期内相对第 48、64、80、96、112 刻五次投料，减去前后两个冷却刻的均值。每次都核对左右邻居确实没有投料、完工或吸取。第 128 刻只出料，另列。这个差值仍含投料、压机完工、吸取、同步等待和可能的停顿。只能检查方向对慢变背景是否敏感，不能据此推算一次模拟抽取的成本。

## 复现

从标签 `experiment-52` 的仓库根目录运行。离线重算使用 Python 3.11 以上标准库。

```powershell
python -S -X utf8 tools/hopper52_report.py experiments/52 --output .local/check52
python -S -X utf8 -m unittest discover -s tools -p "test_hopper52*.py" -v
python -S -X utf8 tools/continuity.py --check
```

[清单](runs/manifest.json)记录基线、JVM 参数、源码、生成探针、内容 jar 和原始文件哈希。实测用本机已有 EULA 的隔离独立服，仅向新路径写入。

```powershell
python -u -S -X utf8 tools/hopper52_runs.py .local/new52/runs
python -S -X utf8 tools/hopper52_report.py .local/new52 --output .local/new52/results
```

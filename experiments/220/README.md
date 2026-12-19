# 220 · 复用可见区块的遍历顺序

[采集](../../tools/scan220_runs.py) · [复算](../../tools/scan220_report.py) · [逐刻原件](runs/) · [保存分支](gate.csv) · [配对差值](pairs.csv) · [整服延迟](timing.csv) · [卸载阶段](sections.csv) · [验货](stock.csv)

## 实服结论

**保留原版遍历。** 顺序数组对正常单人稳定段的 processUnloads 均值三组都略快，完整主循环两次快一次慢，分配与尾部也有反例。不同节奏下这段代码本身就会做不同的事。先把保存资格与卸载回调分开，再讨论如何减少持续检查。

和 [219](../219/README.md) 用同一份 [214 冷启世界](../214/README.md)、1,024 个端口和两区块工坊。每个独立 JVM 预热至少 520 刻，记录 768 个完整主循环，扣顶层主动限速。第 129–640 刻为稳定段。每次回读实物均为 40,960 件，原生仓库清空。9 组共 6,912 刻有 8 刻超过 50 ms（0.116%），216 个 32 刻窗口未超 1,600 ms，未测到持续上限。[采集环境与源码摘要](runs/manifest.json)中 base 为准备时的 Git 版本，补丁见 90d043a，以 sources 为准。

| 诊断运行 | 区间 | 预算调用 | 拒绝 | 资格检查 | 读取时钟 | 调用 save | 返回 true |
|---|---|---:|---:|---:|---:|---:|---:|
| 单人冲刺 0RE | 稳定 512 刻 | 1,536 | 1,536 | 0 | 0 | 0 | 0 |
| 单人正常 0RN | 稳定 512 刻 | 780,288 | 0 | 778,752 | 147,968 | 147,158 | 4 |
| 双人移动 0VT | 全部 768 刻 | 1,364,524 | 32 | 1,362,238 | 289,415 | 202,882 | 398 |

正常每刻扫 1,521 次，其中 289 次通过可达和就绪条件。保存函数经常返回 false，但仍可能刷新兴趣点。返回 true 也不能证明字节已安全落盘。冲刺全部 768 刻里仍有 1,521 次检查，全部在开闸首刻，真实过渡不可删。正常与冲刺诊断段的 processUnloads 每刻分别为 188.44、2.40 μs，只有各一进程，包含计数开销。

**慢刻来自同一方法里的另一条路径。** 五次位置变化期间，0VT 对照原迭代器逐项核对 1,398,118 次模拟遍历与 1,362,238 次保存检查的身份和顺序。重建 13 次，共复制 27,463 个引用。第 517 刻调度 1,014 个卸载回调，执行 51 个，随后队列还剩 963 个。第 520 刻起始仍有 545 个，本刻执行 50 个，7 次进入区块卸载钩子。主循环用 108.273 ms，processUnloads 占 105.732 ms，**保存资格检查为零**。第 524 刻才把这批回调耗完。保留线程抢占、GC 和异步完成的不确定性，无法通过扫描优化消掉这个尖峰。详见 [逐刻分支](runs/0VT-scan220.csv.gz)、[循环](runs/0VT-loop.csv.gz)与[区块记录](runs/0VT-cover.csv.gz)。

## 正常单人配对

U 只留 214 计时，关闭新增计数和身份检查。B 为原路径，A 为数组。下表均为每刻 μs，差为 A 减 B。诊断进程不混入配对。

| 顺序 | B 均值 | A 均值 | 相对变化 | P99 差 | tickChunks 差 | processUnloads 差 | 每刻分配差 B |
|---|---:|---:|---:|---:|---:|---:|---:|
| BA | 1,878.49 | 1,698.40 | −9.6% | +155.7 | −49.03 | −52.48 | −6,817 |
| AB | 2,006.19 | 2,125.01 | +5.9% | +43.7 | +29.04 | −2.20 | +55,117 |
| BA | 1,835.84 | 1,768.48 | −3.7% | −483.9 | −29.98 | −9.38 | +56,384 |

第二、三组分配增加超过 55 KB/刻，不能由一次性引用数组大小直接解释。线程 CPU 含主动让出，配对差从 −336 到 +1,038 μs。分配归因需额外采样，本轮不设收益阈值。下一步对比[只遍历非占位项](../223/README.md)，保留原版保存逻辑。

## 复算与重测

~~~powershell
python -S -X utf8 tools/scan220_report.py experiments/220 --output .local/review220
python -S -X utf8 tools/test_scan220_report.py
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/scan220_runs.py .local/new220/runs .local/cache220 $mc $jar $version
python -S -X utf8 tools/scan220_report.py .local/new220 --output .local/new220
~~~

重测前置条件、客户端、默认重建和复用种子参数同 [219](../219/README.md#复现)。本次额外传入 `--reference .local/loop214a/seed`。反例和替身复核如下。

[接管与计数](Scan220.java) · [方法体差分](Check220.java) · [本机复核](check.py) · [第 214 轮原始记录](../214/runs/)

## 为什么测这一处

第 214 轮的三个近端在线进程，各取第 129 至 640 刻，三维度合计的 processUnloads 中位数为 227.6、190.2、265.4 μs，空服分别为 55.1、50.8、46.7 μs。最慢 6 刻占在线进程该段耗时的 21.2%、38.1%、24.6%。即便排除罕见大尖峰，仍有持续差异。去限速空服的中位数仅 0.4 μs。原版冲刺会直接拒绝这段保存扫描的时间预算，不能据此推断加速下相同工作变便宜。

这些数字取 [214 逐刻表](../214/runs/) 的 unload_ns，按进程排序，两中项取平均，单位换成 μs。只有覆盖计数才能判断持续工作落在哪个分支，含全部委托工作的分段时间不能当作可省上限的实测收益。

## 1.21.1 宿主边界

本机校验 [162 固定的包、映射和库序](../162/runs/manifest.json)。以 `javap -p -c -constants -classpath "<隔离实例>/lib/*" aqb aqs apz dwt` 和 [保存时钟检查](../../tools/cut195_map.py) 为准。

另用 `javap -p -v -classpath "<隔离实例>/lib/*" net.minecraft.server.MinecraftServer` 查看 runServer 与 BootstrapMethods。实际进入冲刺分支时，本刻目标用时置零。此时 tickServer 收到的 BooleanSupplier 来自引导项 8，绑定 bT()，固定返回 false。普通轮来自引导项 9，绑定 bu() 即 haveTime()。参数经 tickChildren、ServerLevel、ServerChunkCache 传到 ChunkMap。只对实际执行冲刺的这一轮成立，不能推广到收到 sprint 命令前后、显式保存、停服清理等其他路径。

1. ChunkMap.processUnloads 即 aqb.b(BooleanSupplier)。先处理 toDrop。即使没有预算，仍会照原规则尝试调度 200 项，并应对超出 2,000 的积压。还被生成任务引用的持有者可留在原集合。再检查 unloadQueue，即使预算耗尽也处理初始长度超过 2,000 的部分。队列可异步增加。
2. 最后每次取得 visibleChunkMap 的值迭代器，从头开始。先查本次成功数小于 20，再调用预算函数，再判迭代器还有值。空表也能调用一次预算。达到 20 次成功就直接停止。20 是每次调用的成功数上限，与遍历过的持有者数量无固定比例。
3. 每项的 aqb.d(apz) 即 saveChunkIfNeeded。检查上次保存后有无可达、生成引用与异步依赖状态，再读最新区块。只有 LevelChunk 或 ImposterProtoChunk 才查冷却表并调用 System.currentTimeMillis。到期后调用 save，即使返回 false 也刷新可达性。成功后写入刚才读到的时间加 10,000 ms。save 先请求刷新兴趣点，再读区块未保存标志。提前跳过干净区块可能丢掉这两个动作。异步写入已发起仍可能失败，见[第 195 轮](../195/README.md)。
4. ServerChunkCache.tickChunks 即 aqs.t()。其第一段在 aqb.k() 取得不可修改的可见值视图，紧接着遍历并逐个读取当前 ticking future 的结果，再构造本刻列表。之后还会洗牌并广播。可见表换代与同一持有者的就绪变化相互独立。

## 替换与反例

本版可见表是 updatingChunkMap 的浅克隆。字段 aqb.p 只有构造和 promoteChunkMap 的两处赋值。只替换 tickChunks 里的那一次 getChunks 调用，以及 processUnloads 保存循环取迭代器的位置。第一次模拟完整枚举一个新视图时，把 fastutil 的值按遍历顺序放入 Object[]。后续只复用对象身份和顺序，每个游标独立。每次发布可见表即清空该 ChunkMap 实例的派生字段。旧游标仍可走完手中那一代，静态变量不保留任何区块引用。保存端若看不到同一值视图，直接用原迭代器，避免预算已经耗尽时仍复制整张表。

依赖专用服主线程、1.21.1 已发布表结构不再原地修改、持有者由原版更新。若第三方对同一张表同一键直接换入别的对象，视图身份和长度都不变，普通数组模式会读旧对象。验证模式把它作为必须检出的反例。即便仅修改遍历成本，真实截止、冷却和后台完成的交错也会变化。不同进程间的保存次数不能要求绝对相同。应同时检查预算次数、可达数量、真实提交、尾部负载和停服存档。

这条路径仍是每刻 O(n)，保留每个持有者的所有状态读取、预算调用、POI、冷却、刷新、随机源及模拟顺序。额外常驻为每个可见持有者一个引用、数组头和实例缓存，换代时另付一次完整复制和短期双份引用。在频繁晋升或预算常拒绝时，复制可能超过所省的链式访问。若时间主要在预算函数、异步状态或实际保存，也只会有很小收益。

[Moonrise 1.21.1 的区块遍历](https://github.com/Tuinity/Moonrise/blob/mc/1.21.1/src/main/java/ca/spottedleaf/moonrise/mixin/chunk_tick_iteration/ServerChunkCacheMixin.java) 已维护可模拟列表并复制到临时数组，还调整了洗牌随机源。[其 ChunkMap 改造](https://github.com/Tuinity/Moonrise/blob/mc/1.21.1/src/main/java/ca/spottedleaf/moonrise/mixin/chunk_system/ChunkMapMixin.java) 把卸载、自动保存和持有者管理交给新系统。这里借鉴顺序数组，不引入其实现，保留原版每一项检查和原随机流。没有实测 Moonrise。

## 开关与字段

只在隔离 JVM 接入。Agent 调用 `Scan220.premain(jvm)`，Loop.step 中在提交上一行前调用 `Scan220.step(index)`。缺省关闭。启动时读取 `-Dscan220=trace` 只计数，`array` 只替换，`both` 同时启用两者，`verify` 再将实际取用的每个对象与原版迭代器按引用逐一比对。发现错误立即终止，禁止重放保存。无第二次业务回调。仅 trace、both、verify 输出 scan220.csv。计数和验证会扰动墙钟，不能当作关闭这两项时的收益。

| 列 | 每刻三维度合计 |
|---|---|
| tick_visible | tickChunks 为本刻临时列表申请的容量，取自可见表大小 |
| unloads、drop_seen、scheduled | 到达保存扫描阶段的次数、取出的待卸载键、调用 scheduleUnload 的次数 |
| queued、drained | 每次处理前的卸载回调队列长度之和、实际完成的回调数 |
| visible、budget、denied、checks | 保存阶段看到的表长之和、该阶段调用预算函数的次数、返回 false 的次数、调用 saveChunkIfNeeded 的次数 |
| accessible、ready、timed、attempted、saved | 依次通过可达检查、通过就绪检查、读取冷却时钟、调用 save、返回 true 的次数。只看保存扫描，排除显式 save-all 等其他调用 |
| builds、copied、reused | 新建数组次数、复制的引用数、保存阶段使用数组迭代器的次数 |
| verified_tick、verified_scan | 验证模式在两处实际比对的引用数。原版回退没有第二个数组可比 |

保存阶段正常返回时，`unloads + checks - budget` 为达到 20 次成功的调用数，`budget - checks - denied` 为预算允许后发现迭代结束的调用数。其余由预算拒绝结束，可能已正好查完全部值。逐刻检查 `saved ≤ attempted ≤ timed ≤ ready ≤ accessible ≤ checks ≤ visible`。同一进程内 `verified_tick = tick_visible`，若 `reused = unloads` 则 `verified_scan = checks`，仅限验证模式。

## 独立复核

从仓库根目录运行 `python -S -X utf8 experiments/220/check.py`。需要实验 127 的本地游戏包、映射及 JDK 21。检查完整类可加载，再将本机原版和接管后的 processUnloads、saveChunkIfNeeded、promoteChunkMap、可见视图方法体分别绑定到独立替身。使用真实 fastutil 容器、可控预算、确定性时钟与 CompletableFuture，逐项比较两边完整记录。持有者、区块、写入、卸载回调由替身提供，没有联网或启动游戏服务器。该差分验证控制流和遍历次序，不能验证真实 I/O、实体生命周期或多线程时序。

四种开关各通过 260 组，含空表、20 次成功上下界、同长替换、预算回调内反序换代、异步依赖完成、冷却到期、2,201 项积压。验证组比对 72,826 次模拟输入和 11,278 次保存检查的引用身份。其余 228 次保存检查发生在无可用数组时，直接走原路径。总计 1,308 次 processUnloads，12,603 次保存阶段预算调用，11,506 次检查、7,254 次尝试、6,810 次返回 true，执行 8,804 项卸载回调。所有差分结束后故意在已发布表内原地替换同键对象，验证模式在第 0 项停止。

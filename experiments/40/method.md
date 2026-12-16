# 实验 40　方法与复现

[结论](README.md) · [逐桶查看](cadence.html) · [主实验清单](runs/manifest.json) · [首次补测](diagnostic/manifest.json) · [按目录补测](paths/manifest.json)

## 如何复核

基线 `b925625`，归档 `experiment-40`。离线复算只需要 Python 标准库。复算器核对输入与运行代码指纹、配对顺序、24 份原始表、重载时间、事件因果关系与区域读数。单测还会逐字节比对六张派生表与交互页，并注入版本错误、待写覆盖、晚完成和读回偏差。

```powershell
python -S tools/cadence_report.py experiments/40 --output .local/recheck40
python -S -m unittest discover -s tools -p test_cadence_report.py
python -S tools/continuity.py --check
```

重跑另需[本地测试环境](../../README.md)、已接受 EULA 的 ServerTest 实例，以及与[实验 13](../13/results/manifest.json)相同的 Java 和依赖。可用 JDK21 和 CHRONON_HOST 指定路径。使用新的输出目录，顺序执行主实验与两次补测。

```powershell
python -S tools/cadence_runs.py .local/new40/runs
python -S tools/cadence_quiet.py .local/new40/diagnostic
python -S tools/cadence_paths.py .local/new40/paths
python -S tools/cadence_report.py .local/new40 --output .local/new40/results
```

## 世界与干预

Windows 11 26300，Core Ultra 7 255H，16 个逻辑处理器，约 15.4 GiB 可见内存。HotSpot 21.0.9，G1，512–1536 MiB。Minecraft 1.21.1、NeoForge 21.1.228 独立服，回环地址、自动端口，无玩家、无第三方内容模组。复用[实验 19 快照](../19/snapshot.zip)和[生成器](../../tools/queue_world.py)，普通地形，种子 1002026，结构关闭，和平，视距与模拟距离均为 6。只操作 .local 下的临时副本。

[服务端驱动](Save15.java)使用[第 18 轮的 Tick 入口](../18/Tick18.java)与[第 19 轮的桶](../19/Barrels.java)。512 个常加载区块在 r.6.6.mca 中。编号 i 对应区块 x = 192 + i % 32、z = 200 + floor(i / 32)。每个桶第 i % 27 格初始有 1 + i % 32 个铜锭。每次调用真实 setItem 多放一个，版本号即累计增量。开服先核对每格，第 40 刻全量刷新预热。

| 起始刻 | 接下来 12 刻，每刻在修改后做什么 | 单独读取区域文件的刻 |
|---:|---|---|
| 260 | 宿主自行决定 | 291、494 |
| 510 | saveEverything(true, false, false) | 541、744 |
| 760 | saveEverything(true, true, true) | 791 |
| 800 | 不再修改，统一全量刷新 | 800，检查全部 512 个桶 |

每阶段使用 140 个独立区块。前 20 个每刻改，后 120 个分成六组依次循环，每刻改一组。阶段间保留正常 Tick，前两段各有 238 刻跟踪期，最后一段 28 刻。编号 420–511 从未修改。阶段顺序固定以避免刷新提前清掉待测状态，不能排除阶段顺序、JIT 或缓存效应。三对进程轮换三片区域，每对使用相同位置、输入和顺序。0、3、4 号开追踪，1、2、5 号关追踪。两种 JAR 编译同一批类，区别在于 Mixin 注册列表和追踪开关。关追踪仍保留负载、计时、脏位检查和抽样读档。

## 看得到什么

核对本地 1.21.1 服务端字节码的 MinecraftServer.tickServer、ChunkMap.processUnloads、saveAllChunks 与 saveChunkIfNeeded。正常有预算时，processUnloads 可沿持有者列表尝试保存，每次最多成功 20 个。非刷新请求也会检查保存资格。成功后该路径设置约 10,000 ms 的墙钟冷却。刷新直接尝试保存并等待工作线程。测试未到 6,000 刻周期自动保存，每刻主动请求只复用它的保存入口。完整调用还会处理其他维度、元数据等。上一轮的独立差分日志及压缩策略均未装入服务端。

[写入探针](Trace40.java)只关联已改动的目标坐标。提交时保留 CompoundTag 身份与版本，逐笔核对序列化库存。以 IOWorker 返回的内部 Future 身份识别共用待写项，检查同一项仅最后一个版本进入 RegionFileStorage。跟随线程记录 RegionFile.write 和外层完成回调。保留引用到结束会增加内存占用。其他坐标的区块提交只记数。固定单一世界和无跨维度同坐标写入的负载，不能直接当成通用追踪器。

抽样在 Tick 计时结束后读取整个区域文件，解析延后至最后。追踪组要求抽样时目标在途数为零，并将已写目标的完整 NBT 与最后一次写入逐个比对。最终核验全部库存，再复制关服前世界，跳过 session.lock。每个副本由新进程核对时间和 512 × 27 个格子。文件接口、回调、再次可读及重启分别是不同的观察点，未模拟断电。

## 数据口径

- 每个进程的 [ticks.csv](runs/0/ticks.csv) 从第 260 到 800 刻。begin 到 end 包含输入、主动保存与 tickServer 主体，排除主动限速、刻后计数、区域复制与校验。edited 到 saved 是调用区间，没有调用时仅剩打点开销。CPU 和累计分配仅为服务器主线程增量，CPU 时钟可见约 15.625 ms 量化。heap 是采样时整个 JVM 已用堆。qin、qout 是刻首、刻末目标未完成数，不代表全部后台队列。
- gate 与 blocked 是已修改且仍脏的区块走到冷却判断的次数，以及在判断前重新读取系统时钟时尚未到期的次数。同一区块会多次检查，临界处可能差一毫秒。left0–2 是各阶段已动过且仍脏的目标数。[changes.csv](runs/0/changes.csv) 按顺序记录修改前、后、刻末脏位。
- [writes.csv](runs/0/writes.csv) 的 requested、returned 是 ChunkStorage.write 的入口及返回，queued 在待写项创建或替换后，entered、left 包围存储调用，begin、end 包围区域写入，done 为完成回调。size 是传入缓冲区的剩余字节，未含扇区填充、头部或设备写放大。[disk.csv](runs/0/disk.csv) 单独记录每次读取及库存版本。关闭追踪时写入表为空，相关原始计数零值代表未采集。
- 主实验时间戳为进程内相对纳秒。[逐窗](windows.csv)与[汇总](summary.csv)按修改期、跟踪期与统一刷新分开，分位数取上整秩。[配对](pairs.csv)取开减关，early_differences 比较同位置的首个读数。[流量](flow.csv)按修改来源归类，early_files 按发出请求的刻计，last_ms 从阶段开始到最后一个终版的回调，包含刻间等待。[读数](visibility.csv)按组统计，phase_dirty 为整阶段的脏区块数。
- [独立补测](quiet/Save15.java)从同一快照重开，无桶修改，第 40 刻预热，第 80–103 刻连续全量刷新。JFR 包住每次调用，保留选定文件的写入、强制同步和 GC 暂停。[事件](diagnostic/quiet.csv)仅输出文件类别和时间等数字，原始 JFR 留在临时目录随实例销毁。[按调用汇总](barriers.csv)取与各事件重叠的最长时段，不累加并发耗时。该诊断独立于主实验，不能回填先前进程缺失的细节。
- 首次补测的 fixture 只看文件名 r.6.6.mca。发现每次固定 40 笔后，[第二次补测](../../tools/cadence_paths.py)保留第一次的源文件与指纹，在临时编译目录加入父目录白名单和 bytesWritten，生成[独立事件表](paths/quiet.csv)。按文件名和直接父目录分辨 region、entities、poi，未保留维度与文件偏移量。单测逐次复核实体写入次数、总字节和 8 KiB 请求数。两次补测各有一个 JVM，只作定位线索。

# 实验 41　方法与复现

[结论](README.md) · [运行清单](runs/manifest.json) · [逐进程窗口](windows.csv) · [汇总](summary.csv) · [逐区块查看](entities.html)

## 离线复核

Git 基线 `3d16fef`，归档 `experiment-41`。从根目录执行，离线只需 Python 标准库。

```powershell
python -S tools/entities_report.py experiments/41 --output .local/recheck41
python -S -m unittest discover -s tools -p test_entities_report.py
python -S tools/continuity.py --check
```

[复算器](../../tools/entities_report.py)核对 24 个原始文件、世界、源码与重载时间，逐笔检查保存和完成顺序、完整记录、位置表、扇区互斥及窗口末尾文件。控制组只采集 Tick 与窗口末尾文件。[测试](../../tools/test_entities_report.py)会逐字节比对六个派生文件，并覆盖等长变化、损坏头部、错位、截断、晚完成及未确认的情况。

## 重跑独立服

使用新的输出目录。需要[本地测试环境](../../README.md)的 .local/libraries、已接受 EULA 的 ServerTest 和与[实验 13](../13/results/manifest.json)相同的 Java 及依赖。可用 JDK21 和 CHRONON_HOST 指定路径。脚本只在临时目录复制测试实例，绑定回环地址和临时端口。

```powershell
python -S tools/entities_runs.py .local/new41/runs
python -S tools/entities_report.py .local/new41 --output .local/new41/results
```

Windows 11 26300，Core Ultra 7 255H，16 逻辑处理器，约 15.4 GiB 可见内存。HotSpot 21.0.9，G1，512–1536 MiB。Minecraft 1.21.1，NeoForge 21.1.228。复用[实验 19 快照](../19/snapshot.zip)及[加载票据](../19/Barrels.java)，种子 1002026，普通地形、结构关闭、和平，模拟和视距均为 6，无玩家、无第三方内容模组。沿用[实验 25](../25/method.md)对 C2ME 0.3.5.0 分配和 Moonrise v1.2.1 的 NBT 与同步选项的对照，没有运行或移植这些模组。

用本地 JDK 的 javap -p -c 核对 ServerLevel.save、PersistentEntitySectionManager.autoSave 与 saveAll、EntityStorage.storeEntities 与 flush、RegionFile.write、writeHeader 和 flush。宿主已有空区块记录，非空时遍历实体创建标签。全量刷新会等待存储同步并处理队列。沿用[第 35 轮文件打点位置](../35/Stages35.java)，增加实体标签身份、异步完成、实际文件记录与最终区域文件的逐笔核对。未改变同步选项或保存结果。

## 输入和时序

[驱动](Save15.java)从 entities/r.6.6.mca 按位置表升序取 20 个槽，各选 Java UUID 自然顺序最小的已有实体。没有冻结实体或取消 Tick。第 40、68 刻全量刷新预热，80–91 刻观察普通运行。第 100 刻起每隔 32 刻一个窗口，计六窗。预备刻 row 0 将目标名称恢复为空并全量刷新，作为上次确认版本。row 1–12 逐刻输入并保存，row 13–24 正常跟踪，第 24 刻计时后在没有目标待完成写入时读取区域文件。第 285 刻统一刷新、核对库存并在关服前复制世界。每份副本用新进程检查初始游戏时间、等待实体加载后核对原 57 个 UUID 的所在区块与自定义名称、512 个桶的全部格子。文件读回另核对实体类型。

| mode | 保存入口 | 每刻改动 |
|---|---|---|
| −1 | 普通运行 | 无 |
| 0、1、2 | saveEverything(true,false,false) | 分别为 0、1、20 个区块 |
| 3、4、5 | saveEverything(true,true,true) | 分别为 0、1、20 个区块 |

改名使用 chronon41-101 至 chronon41-112。每刻改 1 个区块时依次轮换，三对进程从槽 0、7、14 开始，取模 20。三对进程分别按 032514、415302、254130 执行。0、3、4 号注册[追踪 Mixin](Trace41.java)，1、2、5 号只注册同一 Tick 驱动。每对从相同快照开始、输入顺序相同。只有三对，不能充分消除进程、阶段次序、JIT 和磁盘波动。启用追踪会保留标签和缓冲区副本，可能影响分配和 GC。关闭追踪也包含共同计时与驱动开销。

## 原始文件

- [ticks.csv](runs/0/ticks.csv) 的 begin、edited、saved、end 依次为 tickServer 入口计时、完成输入、主动保存返回、tickServer 返回前。排除刻间限速、采样文件读取和重载验证。cpu 和 alloc 为主线程增量，heap 为 JVM 已用堆，CPU 时钟约 15.625 ms 量化。qin、qout 为目标未完成请求数。wait0、wait1 分别累计主世界实体存储 flush(false)、flush(true) 调用，forced 是目标区域文件 flush 耗时。未追踪时上述探针计数为零。
- [writes.csv](runs/0/writes.csv) 每笔保留 EntityStorage 入口、提交 SimpleRegionStorage、返回、存储方法返回、RegionFileStorage 入口、数据和文件头各一次 FileChannel.write 的起止、存储结束与回调时间。以同一 CompoundTag 对象关联，按真实顺序记录，不以槽位猜测。offset、size 以字节计。时间均为进程内相对纳秒。
- [records.gz](runs/0/records.gz) 按 writes.csv 顺序，依次为 4 字节大端 NBT 长度、完整未压缩 NBT、size 字节实际记录和 8,192 字节文件头。未压缩字节由保留的标签在实验结束后再次编码，要求与实际记录解压结果逐字节相同。[images.gz](runs/0/images.gz) 为六份实体区域文件，每份以 4 字节大端 Tick 和 4 字节大端长度开头。控制组没有逐笔记录，仍保留六份文件。存档只含隔离快照里的游戏实体。
- [读取器](../../tools/entity_nbt.py)仅支持该快照内联 DEFLATE 和当前 NBT 结构。文件头比较检查当前槽外的所有位置和时间戳字节。连续比较以同坐标上次提交为基准，额外检查上次完成时间。跨进程完整哈希和属性排列差异见 [images.csv](images.csv)，排序只用于诊断。
- [flow.csv](flow.csv) 的 fork −1 汇总三个追踪进程。service 从进入区域存储到返回，含观测复制和文件调用，data 与 header 只计实际调用，serialize 含实体存储入口到提交之间的工作，callback 为提交到完成的逐笔均值，after 为最后完成晚于刻末的正差均值。duplicate_B 将可确认重复记录连同对应头部计入，未证明头部可以省掉。raw_peak_B 为单批未压缩 NBT 总量峰值。分位数取上整秩，[配对](pairs.csv)按开减关。

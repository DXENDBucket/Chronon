# 实验 38 的方法与复现

[结论](README.md) · [输入与校验](Trace38.java) · [计时实现](Fold38.java) · [宿主邮箱](Mailbox38.java) · [运行器](../../tools/fold_runs.py) · [离线分析](../../tools/fold_report.py) · [专项测试](../../tools/test_fold_report.py)

## 参照

[SQLite 的 WAL 说明](https://www.sqlite.org/wal.html)讨论读者可见的提交位置与检查点推进的关系。本轮将读者限定为必须单独读取原版文件的程序，以第 6 批结束为额外观察点，不提供通用数据库并发语义。[第 37 轮](../37/method.md)记录了 PostgreSQL 17、Chunkis 和 Linear 的相关设计与本轮复用的日志格式。没有引入第三方存储代码。

本机为 Minecraft Java 1.21.1、NeoForge 21.1.228，Windows 11 10.0.26300，NTFS，Core Ultra 7 255H，约 15.4 GiB 可见内存。JDK 21.0.9，`-Xms512m -Xmx1536m -XX:+UseG1GC -Dfile.encoding=UTF-8`。[清单](runs/manifest.json)记录基础提交、对应机器、依赖、输入、编译结果和各进程数据哈希。使用本机已有的服务端依赖，所有区域写入都在临时目录中。

## 宿主已有行为

[1.21.1 ChunkMap 字段](https://mappings.dev/1.21.1/net/minecraft/server/level/ChunkMap.html)包含保存冷却。核对清单中的 NeoForge 与服务端 srg 文件，`saveChunkIfNeeded` 会检查坐标对应的到期时间，保存成功的分支写回当前毫秒值加 10,000。此处不能推断所有强制保存或卸载路径都遵循相同冷却，也不代表定期存档周期。可在同一依赖目录下核对字节码。

```powershell
$server = (Get-ChildItem .local/libraries/net/minecraft/server -Recurse -Filter '*-srg.jar').FullName
$neo = (Get-ChildItem .local/libraries -Recurse -Filter 'neoforge-21.1.228-server.jar').FullName
javap -p -c -classpath "$neo;$server" net.minecraft.server.level.ChunkMap
javap -p -c -classpath "$neo;$server" net.minecraft.world.level.chunk.storage.IOWorker
```

复用[第 22 轮的阻塞扫描办法](../22/Contracts.java)，在独立 JVM 的真实 IOWorker 上做 18 组测试。每组只放一个固定扫描坐标作为闸门，目标使用独立的简单版本号标签。第一个扫描暂停时提交一段前台请求，再提交第二个扫描。释放前一个扫描后，等待第二个扫描进入，观察 pendingWrites 的完整键集，确认所有写入 future 均未完成。解除阻塞，等待每个 future 和 synchronize(true)，读回最新标签。关闭后重新打开核对全部目标。每 1、6、12 批排队的试验分别得到 12、2、1 个观察值。它们展示待写合并的受控边界，不估计真实游戏的命中率。未改动 IOWorker，没有启用预压缩。

## 序列、确认与导出

[第 33 轮捕获](../33/README.md)提供旧区域和 480 个有序坐标。[第 37 轮字段表](../37/fields.csv)给出桶内铜锭数量和 LastUpdate 的字节位置。修改序号 i 从 0 至 479，区块数 N 取 480、360、240、120、80、40。

- N 为 480 时严格沿用原顺序，其他档的起点为 `(200 × 进程号) mod 480`。目标为 `(起点 + i mod N) mod 480`，每次在原始数量上加 `1 + floor(i/N)`，更新时间为 `261 + floor(i/40)`。每批内无重复，跨批按环形次序返回。所有物品数在 1–64 内，其他字节不变。各档 480 份原始 NBT 总长 19.86–21.25 MB，同一进程同一档的四条路径输入完全相同。进程间轮换目标以减轻位置组成偏差。没有覆盖随机、突发、跨区域或物品类型变化。
- 0 直写。每批先压缩 40 个 NBT，再按序经真实 RegionFile 同步写入。第 40 个调用返回后记确认。它不提供整批崩溃原子性。
- 1 逐笔导出，2 末尾合并，3 中途读档。三者都用[同一个编码器](../37/Wal37.java)，需要旧值时才解压。每批追加完整帧，`force(true)` 返回后才更新内存版本并确认。全部保留旧基底和 12 帧，没有日志截断。末尾重新读取基底和日志，从完整恢复结果中选出要导出的条目。1 逐笔导出所有 480 个版本，2 仅导出各槽最后一个版本。3 在第 6 批确认时先恢复、合并、写出并关闭，再读取一次完整区域文件。末尾用旧基底重放 12 帧，只将后 6 帧内各槽的最终版写到此前已更新的副本。额外读者只在 3 中出现，另列读文件耗时。没有并发读取写到一半的文件。
- 合并时逆序扫过当前区间，以 1,024 位集合记录已选槽，再倒转选中列表，保持最后一次出现的先后顺序。选择开销随区间内更新数线性增加，临时列表与不同槽位数成正比。帧序列仍保留所有原始版本。只有当前区间允许放弃中间文件可见性时才适用。未知回调、卸载、备份和原版强制保存尚无适配层。不可将其用于玩家存档。

## 校验与统计

每窗先从同一基底复制干净目标，复制和最终检验在计时外。Java 验证所有现存区块，检查扇区范围、不重叠、更新处的时间戳和最新 NBT、未修改位置的目录项和存储内容。合并允许重新布局，未使用扇区不要求相同。中途快照也在计时后核对。每个进程每档保留末尾合并的日志，独立截取前 1–12 帧，每次从基底重放，逐笔比对完整字节。所有日志路径的摘要必须匹配。Python 另行解码这 48 份日志，核对各版本、压缩长度和写回量。480 档日志必须与第 37 轮逐字节相同。断电、确认下界和切换世代的限制同[第 37 轮](../37/method.md)。

8 个独立 JVM 各先用 120 档预热四条路径，随后 6 档各 4 窗。每档按四阶 Williams 设计，位置和组内前驱平衡。每个进程同档同路径只测一窗，跨档顺序轮换。分位用向上整秩，每档每路径仅 8 窗、96 批，窗内相关。P99 在此样本数下等于最大值。原始数据包括编号 −4 至 −1 的预热窗。

- 时间默认 ns，gc_ms 为毫秒，存储和分配为字节。active 从准备到关闭及全部导出结束，扣除每批主动限速等待。paced 不扣等待。批次按固定起点每隔 50 ms 到达。work 从开工到确认，response 从计划到达到确认，prior 统计开工前在计划时刻仍未确认的此前批数，unfinished 是 600 ms 仍未确认的批数。末尾导出不占用已结束的确认区间，全部计入窗口。没有外推可持续容量。
- CPU 为当前线程的窗口差值扣除主动限速段，粒度约 15.625 ms。堆在批次、导出阶段及窗口结束采样。index 覆盖筛选和计数器读取，index_alloc 为该段线程分配。逻辑字节含日志以及区域数据、5 B 帧头与每次 8,192 B 区域头，不含末尾补零、目录或设备额外流量。
- [差值](pairs.csv)按进程、区块数配对，候选减参照。[汇总](effects.csv)的 first 和 second 按候选先后分组，omit_min、omit_max 为逐一排除一个进程后的均值极值。总体均值保留全部数据。

## 复现

从实验标签的仓库根目录运行。离线复核只需 Python 标准库及与第 33 轮兼容的 zlib。

```powershell
python -S tools/fold_report.py experiments/38 --output .local/recheck38
python -S -m unittest discover -s tools -p test_fold_report.py
python -S tools/continuity.py --check
```

重新实测使用与第 37 轮相同的本地依赖和 JDK 21，JDK21 环境变量可指定根目录。使用新的输出目录。运行器会检查库和工具版本，先做邮箱测试，再依次启动 8 个计时进程。

```powershell
python -S tools/fold_runs.py .local/new38/runs
python -S tools/fold_report.py .local/new38 --output .local/new38/results
```

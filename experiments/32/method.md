# 实验 32 · 同步写入次数与首笔长尾

## 正式测量前的设计

独立文件实验，固定实验 19 快照 world/level.dat 的 1,644 字节。主比较为每 50 ms 调度一次时，分开写 10 和 1,634 字节与一次写 1,644 字节的整段时长差。重复比较从已经序列化的 3,309 字节 NBT 开始、包含实际 GZIP 和缓冲成本的路径。另测不主动限速的连续提交，区分两种节奏。检查首笔、所有写入和完整临时文件路径是否同向改善。沿用第 31 轮 10 ms 慢写和 50 ms 预算作为对照，阈值只适用于所标计时段。

八个进程串行启动，各两段。每段先连续预热 64 次，再测 256 次。每四次覆盖全部路径，各进程每个节奏各有 64 组。保留全部异常慢样本，逐进程和留一进程比较。前后顺序、位置和前序平衡。创建至关闭计入，读回与清理单列。实际正式测量期间不额外启动服务端或模拟区块写入。先前简短试跑仅用于检查路径与字节。


## 主实验后追加的对照

主实验里，首笔 ≥10 ms 的样本只出现在两笔路径，且集中在少数进程。为区分少一次文件调用与第一笔只有 10 字节这两个因素，另起八进程，维持完全相同的已压缩数组、写入顺序和文件选项。依次比较首笔 10、822、1,634、1,644 字节，前三条各补一次剩余字节，最后一条只写一次。每组四个样本，切点位置用另一套平衡顺序。测量前决定沿用两种节奏，分别检查整段、首笔及次笔 ≥10 ms 次数和耗时。追加对照单独报告。


## 路径与输入

本机用 JDK 21 的 `javap -p -c` 复核 Minecraft Java 1.21.1、NeoForge 21.1.228 的 `LevelStorageSource$LevelStorageAccess` 与 `NbtIo`。沿用[第 26 轮的文件边界](../26/method.md)和[嵌套流对照](../26/WriteShape.java)。宿主先创建临时文件，再以 `SYNC, WRITE, CREATE, TRUNCATE_EXISTING` 打开。完成后调用的 `Util.safeReplaceFile` 不在此实验中。没有启动游戏，也没有向玩家存档写入。

[输入](../19/snapshot.zip)取自关服快照。读 ZIP 时核对 seed.json 的 SHA-256 及 GZIP 头 `1f8b08000000000000ff`。解压一次备好 NBT 字节。在项目的 .local 下为每个 JVM 单独建临时目录，每次 `Files.createTempFile(root,"level",".dat")`，再按上面的选项打开，关闭返回后读回全部字节与原件比对，删除该文件。核对调用次数、长度、flush 和 close 次数。任一步失败都不能归档为成功运行。

| suite | mode | 交给文件流的字节数 | 准备与提交 |
|---|---:|---|---|
| runs | 0、1 | 10 + 1,634 或 1,644 | 同一已压缩数组，传偏移和长度 |
| runs | 2 | 10 + 1,634 | 重建 JDK 流，文件外包 BufferedOutputStream，向 GZIPOutputStream 上层再包 BufferedOutputStream 和 DataOutputStream，输入序列化后的 NBT |
| runs | 3 | 1,644 | 用本次调用独占的 8 KiB Frame 代替靠近文件的缓冲区，压缩流顺利关闭后一次写出有效部分 |
| cuts | 0、1、2、3 | 10 + 1,634、822 + 822、1,634 + 10、1,644 | 全部使用已压缩数组 |

[主程序](Sync32.java)用一次 data.write 送入已序列化的 NBT，未重做对象遍历。mode 2 实测底层 flush 三次，close 两次，其他路径分别为零和一次。次数指 Java 流边界，无法推出内核调用、写缓存或设备操作次数。mode 3 将压缩结束移至唯一一次文件写入之前，内存分配和复制均计时。[切点脚本](../../tools/sync_cuts.py)在临时目录只替换提交函数和形状检查，清单另存生成源码哈希。

## 顺序与计时

- 每套先后启动八个测量 JVM。进程 f 的第 p 段用 `cadence=(f+p)%2`，0 连续，1 按 50 ms 计划。预热不等待，复用该段顺序的最后 64 项，序号 −64 至 −1。为每连续 16 次将 0132、1203、2310、3021 用 SHA-256 键排序重标号和换行。每个位置各模式出现一次，四元组内部每对不同模式的有向相邻关系出现一次，跨组边界不约束。键含种子、进程、段、块、排列用途与编号，cuts 用进程号加 8。两套间不配对。
- 原始时刻用同 JVM 的 System.nanoTime 差值。计时单位 ns，gc_ms 单独用 ms，容量与分配用字节。wall 从 begin 至 end。create 和 open 分别截止 created、opened。before 截止首笔开始，first 和 second 只含文件 write，between 是两笔间隔，after 截止第一次 close 开始。close 含该次关闭、可能重复关闭及返回，close_ns 是流内关闭用时之和。没有次笔时其用时与间隔记零，次笔分位数留空。outside 等于整段减两笔写。压缩可跨写前和笔间，不能仅比较 before。
- 仅限计划提交段，due 从首项计划时刻起每次加 50 ms。未到点用 parkNanos，过点立即执行，计划不重置。lag 是实际开始减 due，late 表示 end 严格晚于 due + 50 ms。prior 为到点时未关闭的前序文件数，unfinished 为下一计划时刻仍未完成的本项及前序数。根据完成记录反推，包含尚未启动的到期任务。这里用串行调度，没有后台线程池。连续段无计划期限，对应列留空。
- 主线程 CPU 与分配分别取 ThreadMXBean 差值。heap 是每次完成后的已用 Java 堆采样，未计进程常驻和原生压缩器内存。GC 为计时区间两侧管理计数器之差。readback 含计数器收尾、检查和读回，delete 单列。两项在 wall 外，仍可能拖慢后续启动。记录驻内存，两段结束才导出。计时器和流包装成本未扣除，额外的一笔也多一对时间戳。
- [统计脚本](../../tools/sync_report.py)先核对源码、输入、清单、原始记录和时序。[逐次](trials.csv)只列正式样本。[按段](phases.csv)的 elapsed 从首项实际开始到末项关闭返回，span 到末项清理结束。[汇总](summary.csv)的 fork 为 −1 时合并八进程。分位数用向上取整的秩，各列独立计算。[配对](pairs.csv)在同套、同节奏、同进程、同四元组内用候选减基线。[差值](effects.csv)的 low、high 为各进程均值极值，drop_low、drop_high 为每次去掉一个进程后剩余样本均值的极值。按先后、GC 和双方首笔均低于 10 ms 分层只做敏感性检查，未据此删除样本。相邻值可能相关，不能把 512 对当成 512 次独立进程重复。

## 复核与重测

基线 73eb628，Windows 11 10.0.26300、NTFS、Core Ultra 7 255H、16 逻辑处理器、可见内存约 15.4 GiB。Oracle JDK 21.0.9、Python 3.13.7，JVM 选项 `-Xms512m -Xmx1536m -XX:+UseG1GC -Dfile.encoding=UTF-8`。无需第三方 Python 包或游戏依赖。测量版源码、编译产物、种子、顺序和原始记录的 SHA-256 或实际值见[主清单](runs/manifest.json)与[追加清单](cuts/manifest.json)。归档的采样脚本和 Java 文件受哈希校验。

在仓库根目录从归档复算及测试分析器。

```powershell
python -S tools/test_sync_report.py
python -S tools/sync_report.py experiments/32 --output .local/recheck32
```

仅重跑[行为测试](FrameCheck.java)可用以下命令，JDK21 指向 JDK 根目录。

```powershell
if (-not $env:JDK21) { $env:JDK21 = 'C:\Program Files\Java\jdk-21' }
& "$env:JDK21/bin/javac" --release 21 -encoding UTF-8 -d .local/check32 experiments/32/Sync32.java experiments/32/FrameCheck.java
& "$env:JDK21/bin/java" -cp .local/check32 FrameCheck experiments/19/snapshot.zip
```

重新实测用 Git 工作树和新目录。[主实验](../../tools/sync_runs.py)会先跑行为测试。按顺序单独执行两套，保持同一磁盘和系统负载条件。各自的原始输出目录必须尚不存在。本轮采样父目录为 .local/sync32。

```powershell
python -S tools/sync_runs.py .local/repeat32/runs
python -S tools/sync_cuts.py .local/repeat32/cuts
python -S tools/sync_report.py .local/repeat32
```

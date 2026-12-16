# 实验 44　测量与复现

[结果](README.md) · [交互图](observer.html) · [运行清单](runs/manifest.json) · [主脚本](../../tools/observer44_runs.py) · [复算器](../../tools/observer44_report.py)

## 离线验证

基线 `9c958d1`，归档 `experiment-44`。在根目录运行，只用 Python 标准库。保留[第 43 轮](../43/method.md)的原始表和图像作为比较依据。

```powershell
python -S tools/observer44_report.py experiments/44 --output .local/recheck44
python -S -m unittest discover -s tools -p test_observer44_report.py
python -S tools/continuity.py --check
```

先校验采集源码、世界、运行顺序、JVM 参数、重载时间及归档哈希，再按提交、读回和 JFR 事件复算。[测试](../../tools/test_observer44_report.py)核对 9 个 CSV 和 1 个 HTML 的每个字节，另检查轮换顺序、错误命中、回调缺失、写头义务、提交乱序、计时缺测、事件覆盖和配对方向。

## 重跑服务端

沿用[本地环境说明](../../README.md)的 .local/libraries、已接受 EULA 的 ServerTest、[第 13 轮的依赖](../13/results/manifest.json)和 JDK 21。可设置 CHRONON_HOST、JDK21。给采集脚本一个尚不存在的结果目录。

```powershell
python -S tools/observer44_runs.py .local/new44/runs
python -S tools/observer44_report.py .local/new44 --output .local/new44/results
```

如需打包图像，执行 `python -S tools/host43_pack.py .local/new44/runs .local/packed44/runs`。保留 CSV 和原始清单，只把 images.gz 无损转存为 XZ，[压缩清单](runs/compression.json)包含采集文件、解压内容和新文件的哈希。两种目录都能复算。

Windows 11 26300、Core Ultra 7 255H、16 逻辑处理器、约 15.4 GiB 可见内存。HotSpot 21.0.9，G1，512–1536 MiB，UTF-8。Minecraft 1.21.1、NeoForge 21.1.228、仅绑定回环地址和临时端口。无玩家和第三方内容模组。复用[第 19 轮快照](../19/snapshot.zip)与[装载票据](../19/Barrels.java)，种子 1002026、和平、关闭结构、模拟与视距均为 6。各 JVM 串行运行。每个测量进程都从快照恢复，用另一个只装 Tick18 的新进程重载其关服前副本。

研究对象沿用[第 25 轮的方法对照](../25/method.md)，包括 C2ME 0.3.5.0 的分配和 Moonrise v1.2.1 的 NBT 与同步选项。本轮没有运行或移植它们。相对[第 43 轮](../43/README.md)的新增内容是移除热路径压缩副本和完成后的请求链，用相同输入测量不同观测强度的影响。

## 分组

| 观测组 | fork | 热路径与观测 |
|---|---|---|
| bare，只测整刻 | 0、3、4 | 仅 Tick18，所有位置均跑原宿主。记录整刻时间、主线程 CPU、主线程分配和堆，不接入存储探针 |
| light，轻量 | 0、3、4 | 同一进程轮换三条路径。保留位置位图、完成计数、强制同步和最后回调时间 |
| jfr，轻量加录制 | 0–5 | 与 light 相同，另用[第 43 轮 JFR 采集器](../43/Diagnostic43.java)记录全部文件写入、强制同步与 GC 暂停 |

匹配的三组用不同顺序运行。0 号按 bare、light、jfr，3 号按 light、jfr、bare，4 号按 jfr、bare、light。其余三种排列只跑 jfr。完整顺序见清单的 plan。每个 fork 都是独立进程中的一套输入和位置编号，同号的不同组不共享 JVM。JFR 组有全部 6 种排列，另外两组使用 3 个循环排列，保证同一负载的三个位置各出现每条路径一次。

[驱动](Save15.java)复用[第 43 轮时序](../43/method.md)。第 40、68 刻预热保存，70–75 刻各路径两刻预热，80–91 刻不请求保存。100–549 刻共 18 个连续窗口，每窗 25 刻。row 0 清空 20 个目标名称并强制刷新，冷启动缓存。row 1–12 主动保存，row 13–24 正常运行，跟踪完成并在窗口最后一刻计时结束后读目标区域文件。第 550 刻复制世界，不额外刷新。重载检查首刻游戏时间 538、第 30 刻全部 57 个 UUID 的区块和名称以及 512 个桶的所有格子。窗口中间的版本没有逐笔重编码核对。

- mode 0、1、2 每刻分别改 0、1、20 个区块，调用 `saveEverything(true,false,false)`。mode 3、4、5 同输入，调用 `saveEverything(true,true,true)`。改动只修改所选动物的名称。单改槽号为 `(row-1+7*(fork//2))%20`。名称随 row 变化，同一输入的三条路径完全相同。
- 每个进程按 `(fork+d)%6` 轮换负载，d 依次为 0、1、5、2、4、3。每种负载三个相邻窗口的 arm 按 012、021、102、120、201、210 取第 fork 个排列，每位加 mode 模 3。
- arm 0 用原路径。arm 1 保留相同记录的位置，始终写文件头。arm 2 在命中时仅当秒级时间戳变化才写头。**bare 中 arm 仅标识窗口位置**。此组没有启用任何候选，三个窗口之间的差异可暴露顺序、热身和系统波动。汇总里空白表示未测，原始 bare 时间表的存储字段保留零占位。

## 存储边界

复用[队列测试](../43/Guard43.java)、[宿主接入点](../43/Hooks43.java)、[失效逻辑与命中条件](../43/Cache43.java)。构建时仅替换两处依赖压缩副本的表达式，使用写入时从 ByteBuffer 读出的格式和完整成功写入的字节数。构建检查替换次数与剩余引用。候选仍要重新构造并序列化完整 NBT，按照字节精确比较。不改变压缩选项、队列、强制同步或 .mcc 清理。未确认、重叠、有更新的请求、位置失效、内容不同均不得命中。仅缓存指定区域单扇区内联 DEFLATE 的记录。

完成回调从标签映射中移除对应请求，断开标签、前驱、区域对象和来源 Tick 的引用。每窗末对最新请求检查完成与释放，核对清空后的标签映射。窗口内仍保留两个 1,024 槽引用数组、缓存条目、上一版本的原始 NBT 与在途请求，另有临时编码缓冲。驱动还保留逐刻汇总及 18 份末尾图像，窗口边界有读回开销。没有测后台线程分配或独立缓存常驻量。整堆峰值受 GC 时机影响。

每个非 bare 进程在隔离目录中运行两组真实 IOWorker 合约测试，覆盖待写覆盖与中间读、同步、清空、绕过候选的宿主写入、.mcc 清理、异常回退和重开。预期两条 `Failed to store chunk [0, 0]` 与一条 `GUARD43_OK 2`。失败写入、回调缺失、短写或窗口末在途会使测量失败。只在文件独占、单写者和已知格式下试验。跳过写入可能改变文件布局、修改时间和错误暴露，外部更改、掉电与模组拦截没有验证。保留发布库原样。

## 读表与解释

- ticks.csv 单调时钟单位 ns。整刻 begin 到 end 覆盖名称输入、保存和正常游戏逻辑，排除主动限速。CPU 与分配来自主线程，计数边界还包括 JFR 区间开关的少量开销。wait1 是目标 EntityStorage.flush(true)，forced 是目标 RegionFile.flush。after 是最后回调晚于该刻结束的非负时长，completed 是整刻加 after。qin、qout 是入口、末尾读到的目标未完成数。回调不保证断电持久化。
- requested、done、stored、hit、payload、header、overlap 用 20 位掩码，位序按位置表。low、high 各用 10 个 5 位槽号还原完整提交顺序，与上一轮同号进程逐笔比较。验证已完成槽、写入与命中互补、每次数据写都有头、始终写头路径的所有头。轻量记录不包含逐笔时间戳，无法独立重建 arm 2 每笔头的决定。bytes 是目标区域 FileChannel 写入字节，不能解释为设备流量。
- [窗口图像](images.csv)对应 images.xz 中按大端 32 位刻号、长度、区域文件排列的记录。验证位置表、独占单扇区、UUID、实体类型、区块和名称。同进程同负载的三窗要求每条压缩记录完全相同。对比第 43 轮相同位置时另计原始 NBT 字节差与实体属性排列差。仅用于定位差异的二次比较按唯一属性 id 排序，不改写采集数据或缓存判等。
- [JFR 区间](events.csv)基于各进程导出的 events.csv，日期时钟与 Tick 序号配合使用。只在含强制同步的区间核对目标写入次数、字节及一次强制同步。异步区间按时间相交展示，同时发生的文件操作可能来自其他刻。各类时长按交集取并集，union_ms 对所有文件与 GC 一起去重，remaining_ms 为录制区间的剩余部分。覆盖量不能等同于阻塞时间。文件路径只导出类别。
- [汇总](summary.csv)按阶段分开，[逐窗](windows.csv)仅 window_ms 累计 25 刻，其余指标取正式 12 刻。分位数按向上取整的秩，P99 等于各格样本最大值。[慢刻](tails.csv)含所有超过 50 ms 的样本，注意 part 一列。
- [配对](pairs.csv)取同一进程、同一 mode 的 base 减 arm，正值表示候选节省。[效果](effects.csv)按进程聚合并报告逐一剔除后的平均值范围。[观测开销](costs.csv)用 0、3、4 号进程的相同窗口，按增加观测后的耗时减之前耗时，正值表示变慢。只有 arm 0 的 light 减 bare 两边都跑原路径。jfr 减 light 在各 arm 都是同种算法。[敏感性](sensitivity.csv)比较相同编号下三种进程内差值。net 从候选省时中减去 bare 的同位置差，shift 取 jfr 省时减 light 省时。这些跨进程量混有运行时波动，只作敏感性检查。

# 34 · 到达节奏与串行编码怎样影响跨批积压

## 正式测量之前

先按路径重查[第 33 轮的时间关系](../33/stages.csv)。第 26 轮中 23 次在当批目标开写之前已经结束、且与前批写入重合的慢首笔全部出现在关闭预压缩的窗口。这里没有独立压缩完成事件。第 30 轮的 Span29.stop 只记录预压缩任务，使用该时刻不能代表串行路径。选择第 26 轮进程 3 的第 0 窗，含 92 ms 慢首笔反例，且与第 33 轮重建的 480 个输入指纹完全一致。刻意选用发生积压的案例，不估计普通存档中的发生率。

用这一窗各刻内的 ChunkStorage.write 入口时刻作为外部请求，独立重做编码和有序文件写入。每批 40 个区块，12 批按固定 50 ms 计划。对照整批在第一笔请求时同时到达与按原记录陆续到达。每种到达节奏分别用已压缩字节和写入线程现场遍历 NBT、压缩、提交。每种背景再比较 level.dat 两笔与一笔。元数据临时文件从相应历史刻内的创建偏移开始。无论有无积压均保持相同计划与有序提交，所有文件读回核对。

八个进程各预热八窗，再测两组各八窗。主看现场串行编码、逐笔到达时，原两笔能否复现前批在途和与前批重叠的慢首笔，一笔能否缩短元数据耗时、推迟后台完成。并列看整批到达与预先压缩的差异。逐 JVM 与去掉一个 JVM 检查波动，保留异常。共同计划时刻与两侧实际开工分开。单次跨批不代表持续增长。短试跑八窗仅验证计时与读回，未计入。若积压只随现场编码重现，下一步优先核算单线程每批的实际工作量与队列，不把全部差异归因到文件同步。


## 复用什么时间

[主线程钩子](../15/Clocks.java)和[原记录器](../25/Save15.java)给出同一 JVM 内的时刻。request 是主线程进入 ChunkStorage.write 后的时间戳，submit 是方法返回时刻。offer_begin、offer_end 夹住邮箱登记。enter、leave 夹住 RegionFileStorage.write，file_start、file_stop 夹住其中的 RegionFile.write。done 为完成回调。主线程发布请求前已经取得区块标签。邮箱会串行调度登记和写入，登记时刻本身可能受之前的磁盘操作挤压。

[第 30 轮](../30/method.md)额外记录了[压缩任务](../29/Span29.java)入队 queued、开工 start、压缩结束 stop。stop 在完成信号发布前，未含提交端逐字节验证、顺序等待和文件写入。双线程 3,840/3,840 笔有 stop，单线程 3,836/3,840 笔有，余下 4 笔槽满回退。无预压缩时 3,840 笔都没有独立的 stop。不能把零填成瞬时就绪，或把历史 file_start 当成释放点再排一次队。详见[覆盖核对](workers.csv)。

本次选择[第 26 轮进程 3](../26/runs/3/)首个窗口，未启用调色板复用和预压缩。使用第 260–271 刻每笔 request 和每次 create_start 相对所在刻 begin 的偏移，重新放在间隔 50 ms 的时间轴上。每批首笔在 0.79–4.09 ms，末笔在 12.56–22.29 ms，元数据创建在 14.74–31.36 ms。保留刻内的时间差和其中可能的停顿，不复制历史跨刻间距、写入完成时间或等待时长。提交时间代表外部请求可用，不代表压缩数据已经可写。

## 受控对照

[运行器](../../tools/release_runs.py)用相同的四百八十条请求和[第 33 轮重建输入](../33/method.md)。8 个测量进程，每进程 24 窗。负编号为预热。三位二进制的各位分别如下，arm 为三项相加。

| 数值 | 位未设置 | 位设置 |
|---:|---|---|
| 4 | 直接用已压缩好的区块负载 | 在写入线程现场编码、压缩 |
| 2 | 本批 40 笔在该批首笔 request 同时到达 | 用各笔自己的 request |
| 1 | 元数据两笔写 | 元数据合并一笔写 |

提前整批到达是合成对照，现实中尚未提交的标签不保证可读。两种节奏使用完全相同的元数据创建计划。第 33 轮则是元数据和全部区块同时启动，不能跨轮当成配对。

- [回放程序](Release34.java)在独立 JVM 加载 Minecraft 1.21.1 的 NbtIo，使用本机 NeoForge 21.1.228 服务端库。预先读成 CompoundTag，实际调用 NbtIo.write。按 JDK 21 javap 核对的 RegionFileVersion 和 RegionFile$ChunkBuffer，输出为 DataOutputStream、BufferedOutputStream、DeflaterOutputStream 和初始容量 8,096 B 的字节数组，前 5 B 写长度和类型。预检每个区块重编码的结果。预先压缩路径直接交付同一负载，未支付提前准备成本，不能等同于第 30 轮实际的双线程路径。
- 复用[Sync32.trial](../32/Sync32.java)的 GZIP、SYNC 与临时文件逐次检查，复用[Duet33](../33/Duet33.java)的区域计划和定点写入。每窗从同一私有副本开始，单线程在 DSYNC 文件上依原顺序每笔写负载和 8,192 B 文件头，禁止短写。末批取回全部结果、补齐、force(true)、关闭、整文件与补零逐字节校验。无异步补写。输入文件和宿主存档均不修改。没有遍历真实世界、邮箱、扇区分配、正式文件替换与真实回调。
- 线程在同一计划时钟独立运行。为避免上一轮接近 15 ms 的唤醒抖动淹没逐笔间隔，剩余超过 18 ms 时先 park 到提前 16 ms 左右，末段用 onSpinWait。记录等待墙钟和 CPU，等待成本不算实际编码或写入，但会占用核心并可能改变频率、调度和 I/O，不能视为发布方案。计时器和守卫未扣除。元数据逐次读回和删除在 wall 外，仍可能推迟下一批。两边仅在窗末汇合。
- 正式第一组对 0、1、7、2、6、3、5、4 加进程对应的偏移并模 8，第二组翻转最低位，预热为第一组逆序。每组内所有进程合计每臂每个位置一次，每个不同臂的有向相邻关系一次，跨组不约束。按同进程、同组和同批号配对，区域数据从相同副本重置。含预热共 2,304 次元数据、92,160 个区块。正式每臂 192 批，16 窗，共 1,536 次元数据、61,440 个区块。

## 单线程的期限条件

考虑固定顺序、单个写入线程的模型。第 i 笔在 $r_i$ 到达，实测工作耗时 $w_i=c_i+d_i+o_i$。回放中 $c_i$ 为写入前准备及编码，$d_i$ 为负载和头部写入，$o_i=0$。宿主中三段为 enter 到 file_start、file_start 到 file_stop、file_stop 到 leave。宿主的首段还包括查找和准备，后两种计时边界有差异。保留各段内部的抢占和等待。模型删除各笔之间的非必要空档，允许前项完成且当前项已到达时立刻开工。

沿用[第 30 轮](../30/method.md)前缀完成时间的思路，这里只有一条串行链，跨批不重置。初始空闲，最早完成为

$$
F_i=\max(r_i,F_{i-1})+w_i=\max_{k\le i}\left(r_k+\sum_{j=k}^i w_j\right).
$$

递推展开即得右式。任一可行安排只能更晚，无额外空档时取等。令 i 为批末笔，截止时刻 $D_i$ 为该批计划开始加 50 ms。若只把每笔的一个阶段 $p_j$ 耗时按相同比例 $x$ 缩短，需要所有后缀同时满足

$$
x\sum_{j=k}^i p_j\;\ge\; r_k+\sum_{j=k}^i w_j-D_i.
$$

右侧非正无需缩短。正值超过对应阶段总量时，即使该段耗时归零也无法达标。其余取各后缀要求比例的最大值。单个批次可能受前批约束，整窗全达标需要取全窗最大值。最早完成只需一次扫描，临界比例逐批向前枚举，时间随笔数和批数的乘积增长。本轮每窗仅 480 笔、12 批。

[预算表](budget.csv)分别以写入前、区域写入为目标，保存向上取整到百万分之一的比例和对应起始笔。0 表示已经可行，1,000,001 表示无法达标。宿主同样按各刻内 request 偏移放入 50 ms 计划。只要求区域写入完成，不含主线程、邮箱其他操作和关窗。解是给定耗时序列的精确条件，不能证明改变真实 CPU、缓冲或设备后的加速比。


## 数据与复现

[原始数据示例](runs/0/)按进程保存。region 的 release、begin、packed、data、end 依次为释放、开始处理、准备完毕、负载写完、头部写完。files 沿用第 32 轮格式。时间默认 ns，gc_ms 用 ms，内存用 B。所有编号从 0 开始。

- [逐批](trials.csv)中 wall 为元数据创建至关闭，response 和 region_response 从该批计划时刻计至各自完成，finish 取较大值。late、level_late 与 miss 分别检查区域、元数据和整体是否严格超过 50 ms。handoff 检查下批首个请求时前批是否仍未完成，末批留空。prior、unfinished 计批初和下一期限时未完成的已到期区块。work 为该批实际处理时间之和，含 pack 和 io。floor 是固定各笔工作量的最早区域完成时间，burst_floor 另将该批及前面每批的请求都提前到各自首笔。binding 为达到 floor 的最近起始笔。
- old_io 和 same_io 为元数据首笔与较早批、本批区域写入区间的重合时长。old_slow 要求首笔 ≥10 ms、old_io 为正且首笔结束不晚于本批首次区域开写。历史表用 JFR 实际 FileWrite，回放用 packed 至 end。历史宿主的实际时刻在[宿主记录](host.csv)与[串行分段](serial.csv)。serial 的 actual 与 floor 按原刻起点，fixed 用等距计划。other 是从首请求与前批储存返回中较晚者到本批储存返回间未计入 work 的部分。
- [逐窗](windows.csv)的 tail、join_tail、closed_tail 从末批计划时刻计至两边完成、收齐结果、区域关闭，另列校验时间。[汇总](summary.csv)的 fork 为 −1 时合并所有进程，P50 等取上整秩。[配对](pairs.csv)和[差值](effects.csv)用候选减基线。low、high 是各进程均值极值，drop_low、drop_high 每次去掉一个进程后重算。进程内样本相关。
- [分析器](../../tools/release_report.py)验证旧档案、输入、92 个依赖 JAR 指纹、顺序、时序、完成和配对数。[测试](../../tools/test_release_report.py)独立前向模拟全部 864 个批次的两种临界比例和低一档情况，另验小队列、空成本和恰好到点。

基线 c89e919，Windows 11 10.0.26300、NTFS、Core Ultra 7 255H、16 逻辑处理器、可见内存约 15.4 GiB，Oracle JDK 21.0.9、Python 3.13.7、zlib 1.3.1。JVM 用 `-Xms512m -Xmx1536m -XX:+UseG1GC -Dfile.encoding=UTF-8`。版本、源码与依赖见[清单](runs/manifest.json)。从仓库根目录离线复核只用 Python 标准库。

```powershell
python -S tools/release_report.py experiments/34/runs --output .local/recheck34
python -S tools/test_release_report.py
```

重新实测需要 JDK 21 和与[实验 13 清单](../13/results/manifest.json)相同的 NeoForge 服务端库放在 .local/libraries。JDK21 可指定 Java 根目录。不会启动服务端。试跑与正式采样使用不同的新目录，本次分别为 .local/release34/pilot 和 .local/release34/runs。

```powershell
python -S tools/release_runs.py .local/repeat34/pilot --pilot
python -S tools/release_runs.py .local/repeat34/runs
python -S tools/release_report.py .local/repeat34/runs --output .local/repeat34
```

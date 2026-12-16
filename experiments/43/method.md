# 实验 43　方法与复现

[结论](README.md) · [主实验清单](runs/manifest.json) · [补测清单](repeat/manifest.json) · [复算器](../../tools/host43_report.py) · [测试](../../tools/test_host43_report.py)

## 离线复算

Git 基线 `60f7cab`，归档 `experiment-43`。在仓库根目录运行，只用 Python 标准库。

```powershell
python -S tools/host43_report.py experiments/43 --output .local/recheck43
python -S -m unittest discover -s tools -p test_host43_report.py
python -S tools/continuity.py --check
```

复算器检查宿主快照、采集源码、原始表与二进制内容的哈希，校验时序、行为和文件后再生成 8 份 CSV 与 [host.html](host.html)。测试逐字节比较 9 个输出，另覆盖次序平衡、压缩档篡改、错误命中、时间戳义务、同步完成与文件事件计数。

## 重跑隔离服务端

按[仓库环境说明](../../README.md)准备 .local/libraries、已接受 EULA 的 ServerTest 和[实验 13](../13/results/manifest.json)的依赖。可通过 JDK21、CHRONON_HOST 指定位置。使用尚不存在的输出目录。每个测试世界只写在临时实例内，绑定 127.0.0.1 临时端口。主实验与补测按顺序执行。

```powershell
python -S tools/host43_runs.py .local/new43/runs
python -S tools/host43_repeat.py .local/new43
python -S tools/host43_report.py .local/new43 --output .local/new43/results
```

[主实验](../../tools/host43_runs.py)先启动 6 个测量进程，每个完成后用只装 Tick18 的新进程读关服前副本。[补测](../../tools/host43_repeat.py)只复跑 4 号次序并同样重载。每个测量进程有意制造两次隔离目录的清理失败。日志预期两条 `Failed to store chunk [0, 0]` 和一条 `GUARD43_OK 2`，重载进程预期零条错误。未启用候选的读档进程只验证状态，不参与性能比较。

Windows 11 26300，Core Ultra 7 255H，16 逻辑处理器，约 15.4 GiB 可见内存。HotSpot 21.0.9，G1，512–1536 MiB，UTF-8。Minecraft 1.21.1，NeoForge 21.1.228。[实验 19 世界](../19/snapshot.zip)，种子 1002026，和平、普通地形、关闭结构，视距和模拟距离均为 6。复用[加载票据与库存检查](../19/Barrels.java)。沿用[实验 25 的已有工作对照](../25/method.md)，包括 C2ME 0.3.5.0 的分配和 Moonrise v1.2.1 的 NBT 与同步选项。未运行或移植这些模组。本轮把[第 42 轮](../42/README.md)的两种保留位置方案接到真实 IOWorker 下游，增加覆盖更新、同步区间、文件读回和完整 Tick 的配对测量。

## 固定输入与轮换

[驱动](Save15.java)从主世界 entities/r.6.6.mca 的位置表依次取 20 个非空槽，各选 UUID 自然序最小的实体修改自定义名称。全部 57 个实体照常模拟。第 40、68 刻预热保存，第 70–75 刻每条路径各两刻预热，第 80–91 刻只观察正常运行。第 100–549 刻有 18 个窗口，每窗 25 刻。

| row | 输入 | 读写边界 |
|---|---|---|
| 0 | 清空 20 个目标名称，重建空缓存 | 强制刷新，提供已确认的上一版本 |
| 1–12 | 按 mode 更新名称后逐刻调用保存 | 正式样本，每刻提交 20 次 |
| 13–24 | 不发起额外保存 | 跟踪完成情况，末刻计时后读区域文件 |

mode 0、1、2 分别改 0、1、20 个区块，调用 `saveEverything(true,false,false)`。mode 3、4、5 使用相同输入，调用 `saveEverything(true,true,true)`。单改槽号为 `(row-1+7*(fork//2))%20`，名称为 chronon41-101 至 chronon41-112。没有跳过存储请求或更改同步选项。

进程 f 取 0–5，六种负载依次为 `(f+d)%6`，d 依次取 0、1、5、2、4、3。同一负载的三条路径相邻。第 f 个排列从 012、021、102、120、201、210 中取，每位加 mode 再模 3 得到 arm。每种负载覆盖所有排列，每条路径在每个位置出现两次。每个进程从同一快照启动，窗口内重新设定目标值和缓存。游戏时间、文件布局、JIT 与堆会随进程内运行变化。按输入状态和逐笔内容比较，未回滚整个进程。

第 550 刻在关服前复制世界，不发起补充保存。[重载](Save15.java)要求首刻游戏时间为 538，第 30 刻检查 57 个原有 UUID 的区块及名称、512 个桶的全部槽位。每个进程仅重载最后一个窗口的副本，之前的各窗口另读目标文件验证。

## 命中条件和失效

沿用[实验 41 的实体与文件观测](../41/Trace41.java)。标签构造、提交、待写替换、读取和同步仍由宿主执行。[接入点](Hooks43.java)在 RegionFileStorage.write 获取输出流时处理队列选中的版本，限当前请求、同一标签对象、指定区域和当前窗口。使用[宿主头部与写入入口](Access43.java)。其他文件照常处理。

- arm 0 采用原编码与区域写入，保留同套追踪。arm 1、2 在区域锁内将完整 NBT 编码到临时数组。[缓存](Cache43.java)按局部坐标索引。前驱必须与缓存请求相同，提交时已经成功完成，判定时没有已知后继，位置未变，原始字节完全相等。只记住实际写出的单扇区内联 DEFLATE 记录。冷启动、不相同或版本不明时用宿主输出流压缩写回。
- 命中时保留原位置，仍通知宿主分析器并清理同坐标的 .mcc。arm 1 每次更新和写回头部，arm 2 仅在秒级时间戳改变时写回。原有区域 flush 和强制同步不变。action 0 为原路径，1 为候选完整写回，2 为复用并写头，3 为复用且跳过写头。
- clear、常规 write 使对应槽失效，close、换文件实例和换窗口重建。候选提交或强制同步异常会停用该会话并传播失败，不自动重试。短写使实验失败。只支持独占、单写者、受控提交线程。绕开本文件对象的写入无法探测。命中会绕过部分存储调用，可能与挂接这些方法的模组冲突。保持宿主行为时选 arm 0，实际部署不装该探针。
- 两个 1,024 槽引用数组之外还要计入每项引用和原始 NBT。采集版本将请求串联并保留所有标签、写入副本和 18 份文件图像到结束。其常驻量随运行长度增长，不能用于长期开服。原路径写数据时也会复制压缩记录，候选命中时没有对应复制。此次没有单独消除这项观测偏差。

[队列测试](Guard43.java)在世界外的临时目录启动真实 IOWorker。用扫描和闩锁固定待写顺序，检查中间读、覆盖、两个请求及同步都不能提前完成、清空后重建、未走候选的写入、清理成功与失败、失败后回退、关闭与重开。没有注入掉电、强制同步失败或外部进程修改。

## 计时与文件

- [Tick18](../18/Tick18.java)在 tickServer 入口和返回处调用驱动。ticks.csv 的 begin 到 end 覆盖输入、缓存初始化、保存和正常游戏逻辑，排除限速、窗口末图像复制和关服。单调时钟单位 ns。wait0、wait1 分别是目标 EntityStorage.flush(false/true) 耗时，forced 为目标 RegionFile.flush。qin、qout 为入口及末尾读到的目标未完成数。末尾读数略晚于 end，允许期间有回调完成。
- writes.csv 从标签构造前到完成回调逐笔打点。service 为目标后台存储调用之和，in_wait 为其与 wait1 的交集。after 是该刻最后回调晚于 end 的非负时长，completed 为整刻加 after。它们仅涵盖目标请求，不能证明设备持久化。CPU 和分配分别统计主线程与后台存储调用，线程 CPU 时钟粒度可达 15.625 ms。heap_peak_B 是整堆已用量峰值。written_B 是目标 FileChannel 写出的字节数。
- records.xz 解开后按提交顺序为大端 32 位长度、结束时重编码的标签、size 字节实际压缩记录，复用时 size 为零。复算器用已确认的上一记录补齐，解压核对名称、类型与内容，再按同进程同输入比较三条路径。images.xz 按大端刻号、长度、区域文件排列，独立检查扇区、位置、时间戳与记录。不同进程不要求压缩长度相等。
- [汇总](summary.csv)区分 warm、prime、active、follow。mode −1 为无主动保存。分位数按向上取整的秩取样。[逐窗](windows.csv)仅 window_ms 累计 25 刻，其余指标取正式 12 刻。[差值](pairs.csv)按进程计算 base 减 arm，[效果](effects.csv)报告 6 个差值的均值、中位数、范围及逐一去掉某进程后的均值范围。窗口 P95 差的均值与汇总样本的 P95 之差分开看。
- [JFR 补测](Diagnostic43.java)额外记录带刻号的区间、文件写入与强制同步、GC 暂停，按路径类别导出，遇到数据丢失报错。原始录制留在临时实例并随实例清理。[对照表](diagnostic.csv)只取 132 个含同步的区间，按 JFR 自身时间轴校验目标字节、写入次数和唯一强制同步。其他文件取区间内发起调用的最长重叠时长。GC 取相交时间。main 列来自原运行，其他文件事件均属补测。异步写入不按所在刻归属。
- [打包脚本](../../tools/host43_pack.py)先校验采集清单，保留原始 CSV 和清单，对两个 gzip 流解码再无损转为 XZ。记录原 gzip、原始内容、XZ 三种哈希并逐字节回读。复算器也接受未转换的目录。可选执行 `python -S tools/host43_pack.py .local/new43/runs .local/packed43/runs`，再将两个路径的 runs 换成 repeat 处理补测。

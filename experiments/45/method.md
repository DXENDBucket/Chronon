# 实验 45　复现与计时边界

[报告](README.md) · [原始清单](runs/manifest.json) · [运行器](../../tools/phase45_runs.py) · [复算器](../../tools/phase45_report.py) · [回归测试](../../tools/test_phase45_report.py)

## 离线复算

从归档 `experiment-45` 的仓库根目录运行，Python 3.11 以上，只用标准库。保留第 19、43、44 轮归档及其依赖。采集时 Git 基线为 `94e7388`，本轮新增脚本和探针由清单中的 SHA-256 固定。

```powershell
python -S tools/phase45_report.py experiments/45 --output .local/recheck45
python -S -m unittest discover -s tools -p test_phase45_report.py
python -S tools/continuity.py --check
```

测试逐字节比较 12 个派生 CSV 和一份离线 HTML，另查快照附件、轮换、伪合并、错误栈或线程、错序、跨刻及重叠归账。第 43 轮用于核对提交顺序和窗口内容，第 44 轮的原始数据与检查器不做修改。

## 重新采集

沿用[第 44 轮环境、驱动与窗口定义](../44/method.md)和[本机路径约定](../../README.md)。需要已接受 EULA 的本地 ServerTest、.local/libraries 和 JDK 21，可设置 CHRONON_HOST、JDK21。仅在独立临时目录中运行，每次给一个新目录。

```powershell
python -S tools/phase45_runs.py .local/new45/runs
python -S tools/phase45_report.py .local/new45 --output .local/new45/results
# 可选的无损归档
python -S tools/host43_pack.py .local/new45/runs .local/packed45/runs
```

- Windows 11 26300，Core Ultra 7 255H，16 逻辑处理器，15.4 GiB 可见内存。Oracle HotSpot 21.0.9，G1，512–1536 MiB，UTF-8。Minecraft 1.21.1、NeoForge 21.1.228，和平，模拟距离与视距均为 6。使用[固定世界](../19/snapshot.zip)、环回地址和随机端口。无玩家或第三方内容模组。前人工作及差异参见[方法对照](../25/method.md)与[元数据实验](../32/README.md)。本轮直接核对已安装 NeoForge 的字节码，未移植第三方实现。
- 每个测量 JVM 使用同一份[第 44 轮驱动](../44/Save15.java)、实体候选和[队列契约测试](../43/Guard43.java)。第 40、68 刻预热保存，70–75 刻三条路径各两刻，80–91 刻自然运行。100–549 刻分 18 窗，每窗 25 刻。第 0 行重置 20 个名称并刷新，第 1–12 行每刻保存 20 个非空区块，第 13–24 行正常跟踪。第 550 刻拷贝关服前世界。每个进程另启仅装 Tick18 的 JVM 检查时间 538、57 个实体及 512 个桶。每次只运行一个宿主。API 调用先结束。机器上仍有日常程序活动和少量本地编辑，未做进程隔离。
- 配对复跑顺序为 2 号 phase、jfr，5 号 jfr、phase，1 号 phase、jfr。三条路径为 0 原路径、1 命中仍写头、2 命中仅在秒级时间戳不同时写头。每种输入的三个位置轮流使用三条路径。mode 0–2 分别改 0、1、20 个区块，调用 `saveEverything(true,false,false)`，3–5 以相同改动调用 `saveEverything(true,true,true)`。只改目标动物自定义名称。不同进程的维度遍历顺序可能不同，按实际身份核对。
- jfr 保留[第 43 轮事件](../43/Diagnostic43.java)，phase 增加[主线程与后台方法界限](Phases.java)及[匿名事件](Diagnostic43.java)。均使用[第 44 轮的轻量写入统计](../../tools/observer44_runs.py)。没有纯净服对照。时间轴的准备刻记为 prime，窗口里 mode 和 arm 描述随后正式输入。
- 逐进程 ticks.csv 为相对纳秒时钟、位图、计数与资源数据，events.csv 为 JFR 的整刻、文件及 GC。阶段组另有 detail.csv 的类别、匿名角色、JVM 线程号和方法类别，以及 system.csv 的秒级 CPU 和内存。JFR 文件、路径、栈和完整服务器日志不随归档分发。images.gz 的解压内容无损保存于 XZ，[清单](runs/compression.json)保留两种形式和解压内容的哈希。

## 宿主调用链与核验

使用 Java 21 的 javap 检查 NeoForge 服务器补丁和通用库。关键方法可按下列方式查看。

```powershell
$lib = '.local/libraries/net/neoforged/neoforge/21.1.228/neoforge-21.1.228'
javap -p -c -classpath "$lib-server.jar" net.minecraft.server.level.ServerLevel net.minecraft.world.level.saveddata.SavedData net.minecraft.world.level.storage.DimensionDataStorage
javap -p -c -classpath "$lib-universal.jar" net.neoforged.neoforge.attachment.LevelAttachmentsSavedData net.neoforged.neoforge.common.IOUtilities
```

1. 每维度的 LevelAttachmentsSavedData.isDirty 固定返回 true，save 调用 serializeAttachments，空值用空复合标签。DimensionDataStorage.save 调用 SavedData.save。后者通过 IOUtilities.withIOWorker 将写出接到已有 CompletableFuture 后。ServerLevel.save 在刷新时调用 waitUntilIOWorkerComplete。
2. 记录每次 IOUtilities.atomicWrite、创建临时文件、移动、JFR FileWrite 与 FileForce。强制同步事件打开栈，只保留分类。每次原子写要求同一线程内依次出现临时文件、force 和移动，所有非区域同步均须匹配 SavedData 和 atomicWrite。按临时文件前缀与维度区分附件和袭击数据。字节数在事件种类、类别和纳秒边界唯一时回连旧表，附件每次共 48 字节。窗口写出长度相同不保证内容相同。
3. 维度队列按实际顺序串行。只在每个维度保存恰好对应一次同维度附件原子写、提交阶段已经开始且刷新时写完不迟于 join 结束时接受配对。[附件表](attachments.csv)的 start_delay_ms 从 DimensionDataStorage.save 返回算起，下限为 0。late_ms 为原子写完成超过所属 JFR 整刻的时间。两者都没有精确到任务入队瞬间。单独核对袭击数据，不按所属刻强行切断后台任务。
4. [事件表](events.csv)沿用第 44 轮计时，区分方法计时与事件覆盖。wall_ms 取驱动内 System.nanoTime，含真实同步和正常 Tick，排除主动限速和窗口图像读取。span_ms 在外层 JFR 时钟上计量。文件和 GC 按整刻裁剪并求并集。remaining_ms 为 span_ms 减该并集。[阶段表](phases.csv)中各 *_only_ms 为主线程父阶段扣除子阶段后的互斥时间，合计为 span_ms。*_gap_ms 为每段中尚未被文件与 GC 并集覆盖的部分，合计为 remaining_ms。dim 汇总三维度，tag 扣掉 levelFile，levelFile 再扣掉 compress 和 replace。compress 包含打开、压缩、写出和关闭，replace 包含整个 safeReplaceFile。tick 表示保存调用以外的时间。
5. join_force_ms 是所有主线程维度 join 与附件同步区间相交后的并集。它和 attach_ms 都按实际发生时间裁剪，可能包含以前提交的工作。ThreadPark、JavaMonitorEnter、JavaMonitorWait 和 ThreadSleep 记录主线程至少 100 μs 的等待。不完整覆盖操作系统阻塞或缺页。正式阶段组秒级样本全机 CPU 最高约 54%，可用物理内存最低约 0.88 GiB，首组最低 0.79 GiB。未采集磁盘队列、硬缺页或其他进程的调用，不能据此推断具体干扰源。
6. 实体要求每笔提交和成功回调位图相等，完整刷新与每窗末尾队列清空。每个连续窗口从准备刻到末尾，核对目标区域 FileWrite 次数与总字节，刷新刻另按第 43 轮检查 force。未进入存储的旧版本只有在非刷新正式刻、下一刻同一槽明确在途且旧请求完成时间不早于下一次修改时才可单列为合并，后继仍须通过写入或后续合并检查，末版不能缺失。该归因结合了宿主契约和位图，未记录每笔内部合并操作。窗口内逐次中间状态未读回。跨进程与第 43 轮相比，108 份图像中 90 份有 4 个记录的属性列表顺序不同，按唯一属性 ID 核对后无其他差异。同一进程相同输入的三条路径压缩记录相同。
7. [汇总](summary.csv)按组、输入、路径和阶段保留 N、均值、最近秩分位数、超时率、主线程 CPU、分配量、堆、排队与完成量。CPU 计分粒度粗，个别慢刻可显示 0。混合正式刻旧 JFR 与阶段组的平均主线程分配为 913,812、912,070 B，刻末堆峰值为 469.87、470.38 MiB。54 对[观测差值](costs.csv)为 phase 减 jfr，含整窗总耗时。相邻刻不视为独立进程样本。

## 首组中止的处理

[首组清单](pilot/manifest.json)在中断后按已生成文件补建，仅证明保留内容的哈希。首个阶段进程已完成重载，紧接的 jfr 进程在窗口边界中止，旧运行器的临时目录随之清理。保留[筛选后的日志标记](pilot/markers.txt)、[阶段](pilot_phases.csv)、[附件](pilot_attachments.csv)、[分类](pilot_forces.csv)和[窗口](pilot_images.csv)。11 个标记包括两次预热、六次路径预热和三次准备刷新。首个全改异步负载中，第三窗的截止刻由此推算为 174，缺失 JFR 的失败进程无法核对具体笔数。

复跑只改运行器的失败记录。再次出现 pending at image 会记录中止，余下进程仍从新快照开始，最终返回非零退出码并拒绝完整比较。没有放宽 Java 驱动的截止时间或重载检查。新采集目录不要求历史 pilot，直接生成主实验表。

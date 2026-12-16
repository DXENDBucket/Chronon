# 实验 46　复现与计时边界

[结论](README.md) · [清单与哈希](runs/manifest.json) · [采集器](../../tools/attachment46_runs.py) · [复算器](../../tools/attachment46_report.py) · [回归测试](../../tools/test_attachment46_report.py)

## 离线复算

从 `experiment-46` 仓库根目录运行。Python 3.11 以上，标准库即可。保留第 19 轮快照和第 43–45 轮程序与依赖。主机采集前版本为 `895b67a`，新探针与驱动的哈希另存于清单。

```powershell
python -S -X utf8 tools/attachment46_report.py experiments/46 --output .local/recheck46
python -S -X utf8 -m unittest discover -s tools -p test_attachment46_report.py
python -S -X utf8 tools/continuity.py --check
```

测试逐字节重建 11 份 CSV 和[交互页](attachments.html)，检查同长假版本、假相等、错前驱、错误入队或写出顺序、同步缺口、静默成功、硬链接、未清理临时文件及最后发布的 gzip 头变化。离线只能核对归档，重新制造文件系统反例需要下述环境。

## 宿主重跑

沿用[第 45 轮](../45/method.md)的已接受 EULA 的 ServerTest、仓库下 .local/libraries 与 JDK 21。路径配置见[根目录说明](../../README.md)。在支持硬链接、DOS 只读属性的 Windows 本地卷运行。使用新路径，工具拒绝覆盖。单独复现反例只需第一条命令，全套采集已包含反例。

```powershell
python -S -X utf8 -c "import sys,pathlib; sys.path.insert(0,'tools'); import attachment46_runs as h; h.lab.WORK.mkdir(exist_ok=True); h.guard(pathlib.Path('.local/guard46'))"
python -S -X utf8 tools/attachment46_runs.py .local/new46/runs
python -S -X utf8 tools/attachment46_report.py .local/new46 --output .local/new46/results
```

- 本次使用 Windows 11 26300、Core Ultra 7 255H、16 逻辑处理器、15.4 GiB 可见内存，Oracle HotSpot 21.0.9，`-Xms512m -Xmx1536m -XX:+UseG1GC -Dfile.encoding=UTF-8`。Minecraft 1.21.1、NeoForge 21.1.228，和平，模拟距离和视距 6，环回地址随机端口。无玩家、第三方内容模组或客户端。没有隔离其他日常程序，采集时仍有少量本地编辑，没有并跑另一台测试服、测试套件或 API 助手。
- [Atomic46](Atomic46.java)将[第 19 轮世界](../19/snapshot.zip)的空主世界附件作为 [A](runs/guard/a.gz)，数据版本 3955。仅把版本降为 3954 并重新压缩得到同长的 [B](runs/guard/b.gz)，不加载 B。临时程序直接使用 NeoForge universal、commons-io 2.15.1 和 slf4j-api 2.0.9。初测当前 JDK 的 fileKey 返回 null，故每条路径都给第一笔目标建立硬链接，以 Files.isSameFile 判断身份。这多加了一个链接，文件系统观察限于该布置。
- 比较前始终已知 A 成功、末笔请求为 A。skip 固定模拟按该旧值省写，保留相同单线程 FIFO 和 Future 等待。写 B 的回调在临时文件写入后等待闩锁，确认两笔都没提前结束再放行。[案例表](runs/guard/cases.csv)中 S 为跳过，E 为捕获的 IOException，no_cleanup 是残留临时文件数。未覆盖 B 自身发布失败、外部持续竞争或断电。
- 按[第 45 轮 javap 命令](../45/method.md)核对安装版本。LevelAttachmentsSavedData.isDirty 恒为真。SavedData.save 编码、加 DataVersion、复制并经 withIOWorker 入队，宿主可在写出完成前清除脏标记。后台 lambda 捕获 IOException 并记录 `Could not save data`。atomicWrite 创建临时文件、调用写出回调、执行 force(true)、关闭并尝试原子移动及必要的回退。不能把队列完成或长度一致当成成功替换。未复制宿主实现。

## 固定输入和配对

1. 每个进程从同一世界恢复，复用[驱动](../44/Save15.java)及[实体契约检查](../43/Guard43.java)。在临时目录对固定源码做唯一匹配替换，编译控制、采集和重载三套配置，比较 class 哈希。两组都注册 [计数器](Levels46.java)，开启同样的实体计数与 [JFR](../43/Diagnostic43.java)。只在采集组启用[两个附件探针](Observe46.java)。顺序为 0 采集、对照，3 对照、采集，4 采集、对照。每对同编号输入，三条实体路径轮换位置，采集组先跑两次。
2. 第 40 刻确认初始三维度没有自定义项，在主世界与下界创建可序列化的 AtomicInteger，末地保持空。第 40、68 刻预热保存，70–75 刻三条实体路径各两次，80–91 刻自然运行。第 100–549 刻共 18 窗。每窗第 0 行重置动物名并刷新，第 1–12 行每刻请求保存 20 个非空实体区块，第 13–24 行跟踪。主世界保持对象身份，第 0 行起为 11，在 3、6、9、12 行分别改为 12、11、12、11。下界始终 17。变化在保存调用前完成。
3. mode 0–2 每刻改 0、1、20 个区块的动物名称，调用 `saveEverything(true,false,false)`，3–5 相同改动并调用 `saveEverything(true,true,true)`。arm 0 为原实体写入，1 命中仍写头，2 命中仅在秒级时间戳变化时写头。第 550 刻复制关服前世界，另起一台注册同一附件、仅启用 Tick18 的服，核对游戏时间 538、512 个桶、57 个实体和附件 11、17、缺失。不补等。若窗口末仍有请求，记录中止并拒绝完整比较。
4. [检查表](checks.csv)含预热与准备刻。每进程共 242 次保存，三维度分别 242 次强制同步，JFR 将每次临时文件 FileWrite 的字节累加到紧随的同维 FileForce。按实际串行顺序每三笔核对三维度各一次，同时校验刷新边界。对照组可以核对文件事件和最后副本，未采集中间编码或逐笔成功返回标记。两组都检查宿主错误日志，保留原有的两次预期实体故障注入。
5. [窗口图像](images.csv)复用[第 44 轮复核](../../tools/observer44_report.py)。每窗末核对 20 个槽和最后名称，同一进程同一输入三条路径压缩记录一致。与第 43 轮相比有 90 / 108 份各有 4 个实体的属性顺序不同，按唯一属性 ID 复核后无其他差异。实体中间版本的合并沿用第 45 轮位图和后继约束。4 号对照第 454 刻 stored=997343，下一刻 overlap=55328 覆盖缺失的四个槽，下一刻全部进入存储。没有逐笔读回实体中间版本。

## 时钟与分母

- 原始目录各含 ticks.csv、events.csv、images.gz 与 level0–2.dat。采集组另存 attachments.csv，共 726 行，含原始 gzip 的 Base64、同维前驱编号和相对纳秒时钟。提交前记录时间和上一笔成功返回标记，入队后用线程局部变量将写出关联到该任务。started 到 returned 从包装任务开始算到 atomicWrite 正常返回处，覆盖镜像、复制和比较，未计后续任务清理。仅当同维前驱已返回才比较。所有切片按维度逐笔解压校验 NBT、独立重算字节相等，并与 JFR 长度、末版实际文件互证。没有每笔重读目标，JFR 字节数本身不能证明内容。
- [逐笔表](trace.csv)从第 70 刻开始，含每进程 6 次路径预热、18 次准备和 216 次正式保存。取 part 为 active 后剩 1,944 行。[分层](costs.csv)按进程、刷新与维度拆分，[总表](overall.csv)汇总正式笔数。wait_ns 从提交前到工作线程开始，after_ns 为超过整刻末尾的时间。pending 在提交时读取，和上笔返回时间有极小采样间隔。copy_ns 只量 toByteArray，compare_ns 量 Arrays.equals 及周边读时，alloc_B 是两段间的工作线程分配差。主线程分配和堆另列。
- [汇总](summary.csv)按观测、负载、路径与阶段分组。[进程](runs.csv)、[刷新分组](totals.csv)只用正式刻，最近秩分位数。[窗口](windows.csv)的 window_ms 为 25 刻总和，其他指标使用正式 12 刻，P95 与 P99 均会落到最大值。[配对](pairs.csv)相减方向为采集减对照。实体回调的 after_ms 与附件 after_ns 是不同的收尾。主线程 CPU 分辨率较粗，不能逐刻把零解释为空闲。刻末堆采样最高约 470 MiB。
- [慢刻](tails.csv)覆盖 ticks.csv 中所有超过 50 ms 的刻。wall_ms 取驱动的单调时钟，包含真实同步和普通 Tick，排除主动限速、窗口图像读取及最终重载。save_ms 覆盖 edited 到 saved，wait1_ms 为实体刷新等待。span_ms 单独使用外层 JFR 时钟。文件和 GC 区间按 JFR 整刻裁剪，重叠取并集，未覆盖部分列为 remaining_ms。并发调用不代表主线程阻塞时长。
- [研究助手](../../docs/assist.md)在采集后接收去标识的窗口与反例表。胜数由本地重算，判断依据是上述原始数据。重建报告和运行测试无需 API。

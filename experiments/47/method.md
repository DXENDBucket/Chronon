# 实验 47　输入与计时边界

[报告](README.md) · [清单](runs/manifest.json) · [驱动](Pace47.java) · [探针](Stages47.java) · [采集](../../tools/pace47_runs.py) · [复算](../../tools/pace47_report.py) · [测试](../../tools/test_pace47_report.py)

## 两种复现方式

从标签 `experiment-47` 的仓库根目录运行。离线检查只需 Python 3.11 以上及标准库，保留仓库中的第 01 轮输入、程序、结果与发布库。主机实验基线为 `231604e`，新增采集代码、生成输入与原始数据由清单固定。

```powershell
python -S -X utf8 tools/pace47_report.py experiments/47 --output .local/recheck47
python -S -X utf8 -m unittest discover -s tools -p test_pace47_report.py
python -S -X utf8 tools/continuity.py --check
```

测试逐字节重建 12 个 CSV 和[交互页](budget.html)。另检查故意篡改的移动、谓词、结果、复用、回退、计时边界与父子区间，包含恰好 50 ms 时不触发告警的边界。

真实重跑需要已同意 EULA 的 ServerTest、本机完整 .local/libraries 和 JDK 21。见[路径设置](../../README.md)及[首轮协议](../01/docs/protocol.md)。指定新目录，避免与其他基准、构建或 API 调用同时运行。

```powershell
python -S -X utf8 tools/pace47_runs.py .local/new47/runs
python -S -X utf8 tools/pace47_report.py .local/new47 --output .local/new47/results
```

Windows 11 26300，Core Ultra 7 255H，16 逻辑处理器，15.4 GiB 可见内存。Java HotSpot 21.0.9，`-Xms1G -Xmx3G -XX:+UseG1GC -Dfile.encoding=UTF-8`。Minecraft 1.21.1、NeoForge 21.1.228。每个 JVM 在独立临时目录启动，使用[原快照](../01/results/snapshot.zip)、同一份[已发布库](../../dist/chronon-neoforge-1.21.1-0.1.0-alpha.5.jar)和实验模组。将安装文件、配置、世界与[原清单](../01/results/capacity/environment.json)比对，102 个依赖文件和 01 的源文件均匹配。端口随机，仅回环地址。无玩家、内容模组或客户端。未隔离后台应用，期间有轻量读表和编辑。初次启动时将有参夹具误作模组入口，NeoForge 拒绝构造。改用独立无参入口后重启，失败发生在世界载入和采样前。

## 固定输入与行为验收

沿用[第 01 轮容量计划](../01/results/capacity/plan.csv)的前四行，维持 20 TPS 目标，不开启 sprint。每条路径均执行完整前缀，问题限定到每刻 16,384 次查询。未测后两档或长期极限。超平坦世界强加载 16 个区块，模拟距离与视距 6，和平，关闭生物生成、随机刻及天气和昼夜变化。

| 阶段 | 盔甲架 | 查询 / 刻 | 平面分布与期望瞬移比例 | 预热 + 正式 |
|---|---:|---:|---|---:|
| jit | 384 | 8,192 | 12×12，75% | 80 + 0 |
| paced_small | 96 | 1,024 | 60×60，1% | 60 + 120 |
| q8192 | 384 | 8,192 | 12×12，75% | 30 + 60 |
| q16384 | 384 | 16,384 | 12×12，75% | 30 + 60 |

每阶段重新生成实体和固定范围，种子 100、42，盒子 2×4×2。由采集器在临时目录从[原 Fixture](../01/src/chronon/Fixture.java)生成相同构造、失效、移动、查询与销毁逻辑，保留[原索引](../01/src/chronon/core/Sensors.java)。新增移动后实际坐标和实体标识的有序指纹。三条路径都在服务端线程先瞬移，再执行同一组只读查询。谓词按 UUID 低位与相对步数奇偶性筛选。每次重新创建的盔甲架都要通过完整 tickCount 与存活断言。

- H 逐槽执行原世界查询。I 只在脚本内启用历史索引，移动前后使相关格失效，命中仍执行精筛、当前谓词和结果构造。所有实体变更都受夹具控制。没有为一般世界提供这种闭集保证。
- B 在场景创建时编译 [EntitySensors](../../chronon-library/src/main/java/dev/chronon/neoforge/EntitySensors.java) 计划，每刻调用一次 scanReadOnly 并消费全部返回对象，逐刻记录 Route。各路径的世界变更均发生在查询之前，查询之间没有外部写入。初始化开销及首次查询另见[冷启动](cold.csv)。
- 独立验证进程 V 每刻只移动一次，先用 H 记录有序的（槽号、实体 ID）和每槽对象列表，再让 I 和 B 各自逐项比对，拒绝漏调、错序或不同对象。保留首轮交错指纹，用首轮 base 和 index 各 244 行复核每阶段首刻和正式刻，另核对复用次数。[验证表](validation.csv)按参考路径计一次调用数。验证进程会重复执行三条路径，不参与计时排名。
- 性能进程分别混合槽号与谓词 ID、每槽返回量与有序 ID，逐刻与 V 核对两个 64 位指纹、移动指纹、计数、路由与索引复用次数。指纹有理论碰撞风险。宿主自发查询全部维持原行为。由于校验方式和进程布局变化，只把 01 的时延作为背景。相关 Lithium 与 Moonrise 方法及版本见[第 01 轮已有工作](../01/docs/round-01.md)，本次没有安装它们或移植代码。

## 进程、统计与干扰

每个性能进程从第 60 刻开始，三条路径各跑 440 刻。路径之间清空脚本实体并重建，不重启 JVM，世界时间、后台状态和 JIT 编译进度会延续。三组匹配输入依次是 0 号 HIB 先轻量后分段、1 号 IBH 先分段后轻量、2 号 BHI 先轻量后分段。每条路径恰好在三个位置各出现一次，但没有覆盖全部六种排列。**三组进程对才是重复单位。** 在同一进程内输入相同，运行位置不同。无法把具体路径的差异与先后次序、热身或外部系统负载完全分开。

[原始文件](runs/manifest.json)为 gzip CSV，verify 单列，light 和 detail 各三个进程，含预热。清单中的源文件和 class 哈希分别记录编译输入和本机产物。两种模组的 class 相同，只有启用的 Mixin 列表不同。分析时先校验哈希，再复查时间轴和行为。[正式逐刻表](ticks.csv)和[慢刻表](slow.csv)以 μs 输出，原始时钟为 ns。所有分位数用最近秩，60 刻的 P99 会落在最大值。

1. **完整 Tick**　两组都在 tickServer 入口完成本刻必要的夹具初始化和队列、分配、CPU 读数后开始计墙钟，返回处立即停止。计入移动、失效、查询、消费、宿主模拟、事件和同步等待。排除主动限速、阶段初始化、写行、跨刻任务和关服。两组均记录 saveEverything 次数和主循环任务。队列仅为主服务端 BlockableEventLoop，done 统计到上次采样结束后完成的 TickTask，首笔含启动期任务。没有测所有后台池的队列。
2. **分段**　detail 额外记录移动、查询和嵌套方法。按本机 javap 核对 tickServer → tickChildren → 三个 ServerLevel.tick → ServerChunkCache.tick。后者依次调用 tickChunks 和无参 ChunkMap.tick，分别记区块模拟和实体追踪。实体遍历为 EntityTickList.forEach 整段，含回调。方块实体为 tickBlockEntities。事件只量 NeoForge 服务器与维度的前后钩子，子事件随所在父段计量。每个父段扣掉直接子段，13 个互斥项合计整刻。total_chunks_us 和 total_levels_us 为额外的含子段指标，不再相加。rest 是同一刻 wall 减 query，含移动。汇总时先逐刻扣再取分位数。未测的轻量分段留空。
3. **CPU**　原始 cpu_start 和 cpu_end 是主线程累计读数。tick_cpu_us 逐刻作差再平均，span_cpu_us 在每个进程的同一正式段取末尾减开头，跨进程加总再除刻数，包含中间各刻之间的工作。该机读数以 15,625 μs 跳变，前者量化误差很大，后者无法去掉刻外工作。两者均不能单独推出查询以外的 CPU 时间或调度等待。spacing_us 是连续两刻计时起点间距的均值，不跨场景或进程。alloc_B 为主线程分配量，堆取各刻结束采样的最大值。
4. **告警**　[20 刻窗口](windows.csv)从正式段开始不重叠地切分。连续三个窗口均值严格超过 50 ms 算作短期告警。时间欠账按每刻耗时减 50 ms 递推，低于零时归零，每段初始为零。它不包含刻间工作、热身积压和主循环追赶策略，不等同于实际队列。保留末尾欠账，不外推长期容量。
5. **对照**　[路径差值](pairs.csv)为候选减参考，[探针差值](probe.csv)为分段减轻量，含进程和系统波动。[分层](strata.csv)按进入实体遍历的维度数拆开小场景。[检查表](checks.csv)记录该数量变更的起始刻。报告可离线复核，不需要调用研究助手。

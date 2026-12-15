# 08 · 输入密度与同刻切换的验证方法

[结果](README.md) · [交互图](density.html) · [宿主探针](../../examples/press-mod/src/probe/java/example/press/PressProbe.java) · [回放程序](ScanReplay.java) · [实验补丁](scan.patch)

## 问题和对照

实验 07 发现同步投料时位图相对分桶更快，逐台扫描又比位图快很多。本轮分别回答两个问题。

1. 保持总机器数和生产节拍不变，逐台扫描在什么输入比例下有优势？
2. 已经接收通知、维护计时器之后，能否只在本刻改变任务的执行方式来获得这一优势？

两项实验的成本范围不同。第一项中的逐台路径直接更新紧凑的 Poll 对象，没有通用回调、调度句柄和定时器。第二项中的三条路径使用同一版 TimedPress 和相同的调度索引，各自维护独立的等价状态。所有路线都接受完整输入。没有在一台机器对外提交产物后重放另一条路径。

## 宿主内核

Git 标签 experiment-08，宿主测试代码 c5c216a，库为 Chronon 0.1.0-alpha.4。沿用[实验 07](../07/protocol.md)中的 Windows 11、Core Ultra 7 255H、Java 21.0.9、Minecraft 1.21.1、NeoForge 21.1.228 和实验 01 快照。JVM、库、源码、依赖与配置哈希见 [environment.json](results/environment.json)。

- 每个独立进程在服务端第 60 刻执行生命周期检查、初始化和首次求值，随后使用 tick sprint。计时在 ServerTickEvent.Post 内，包含投入与更新，保留发生在计时区间内的停顿，不含校验、主动限速等待和世界其余部分。没有真实库存、方块实体、区块生成或第三方内容模组。
- 固定 100,000 台，持续供电，配方八刻。用 java.util.Random 种子 20261216 生成一次排列，每次只给前 n 台各一件。低密度档重复访问同一子集，可能使缓存更热。实验仅覆盖一种空间排列和重用方式。
- 六个新进程，奇数组从低到高、偶数组从高到低。各档 8 轮，每轮 32 刻，第 0 刻投料，第 8 刻完工，其余 30 刻无输入或完工，仍逐刻推进和校验。前两轮预热，后六轮测量。每组对同一相位使用逐台 p、分桶 b、位图 m 的全部六种执行次序。升降压和次序轮换只能减轻缓存、频率和 JIT 偏差。
- 每刻计时外逐台检查库存、产量、进度、运行和电源。按原逻辑核对回调、待办数、最早到期时间、总投入与总产出。没有后台补算。离线脚本重建每行的期望计数和顺序。原始文件包含初始化和预热。
- [统计表](results/summary.csv)中 inject 与 finish 每档各 36 个样本，idle 有 1,080 个样本，cycle 合并以上三者，报告的是每刻耗时。P50/P95/P99 用最近秩。36 个样本时 P99 等于最大值。每组仅 6 次投料，交叉点只能报告区间。Windows 的线程 CPU 时间粒度约 15.625 ms，大量短调用读数为零。used_B 记录含三种路径与世界的总堆采样。
- [逐组比较](results/comparisons.csv)以同组调度器均值除以逐台均值，超过 1 表示逐台更快。poll_wins 为六组中逐台均值更小的组数。ratio_up 和 ratio_down 是三个同方向组的比值均值。组间分歧保留，不插值成固定阈值。

## 同刻切换原型

[回放器](../../tools/scan_replay.py)把 TickScheduler.java 复制到临时目录，只在副本应用补丁，然后用 javac 编译实际压机、调度器和测试。正式库无新队列模式。实验保留时间轮、堆、分层位图与注册表。

- BITMAP 沿用按序取出任务的逻辑。SCAN 在有就绪任务时按注册表顺序直接检查句柄，到期才执行。AUTO 每次 flush 开始时比较中间插入的位图标记数与已用登记位置数。达到阈值就扫描，其余情况仍走原队列。该比值不计已挂入桶首尾的任务，故不等于投料比例。
- 一轮只选择一次。扫描遇到空槽或未到期任务时跳过，执行前从原队列删除。执行后沿用原有的预约和失败语义。回调只能唤醒注册序更靠后的任务，注册和压缩不能发生在回调内，故扫描游标之后的更改仍能被看到。同刻再次 flush 会重新做决定。若允许反向依赖，这个论证不成立。
- 回放在 512 MiB G1 下独立运行，轮换所有 15 档密度，使用宿主相同的投料排列和 32 刻节拍。每 JVM 每档 6 轮预热和 12 轮测量，三条路径按六种排列各执行两次。核对开工与完工次数、最早期限、每个中间刻无到期任务、周期结束无积压及每台机器的最终状态。与宿主逐刻全量读取方式不同，时长不可直接合并。
- wake 包含投料和信号，dispatch 包含投料当刻执行与预约，inject 为两者之和。finish 单列。CPU 和主线程分配覆盖整个 32 刻批次。提交前先运行原调度器差分、边界检查，以及有未到期任务时切换路径、回调取消、重复唤醒和同刻重复 flush 的用例。
- 探索阈值 1% 来自宿主投料结果，后续 40% 是根据首批回放中 25% 和 50% 的表现选出的候选。分别用 3 和 6 个 JVM 测量。未搜索全局最优点。固定排列意味着新 JVM 不等于新工作负载。第一次提高阈值时，旧断言仍期望 4/128 的标记比例触发扫描，计时开始前就失败。改为 4/8 后两档全部重跑。[原用例和先导数据](pilot.zip)单独保存，不并入汇总。

## 复现

宿主和独立回放的离线复核使用[归档源码](sources.zip)。重新运行请切到 experiment-08 标签，确保使用原来的机器和调度器实现。

从仓库根目录运行。离线重建统计只需 Python。独立回放还需要 Git、JDK 21。重新测量宿主需要本机已接受 EULA 的 NeoForge 独立服。测试器只在隔离目录加载探针并自行停服，禁止把 probe 用在游玩实例。重新运行使用新的输出目录。

```powershell
python tools/density_chart.py experiments/08/results
python tools/scan_replay.py experiments/08/replay
python tools/scan_replay.py experiments/08/confirm

$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:JDK21 = $env:JAVA_HOME
$env:CHRONON_HOST = (Resolve-Path ../ServerTest).Path
.\gradlew.bat check libraryTestJars :chronon-library:export
python tools/library_test.py .local/density-repeat --density
python tools/density_chart.py .local/density-repeat
python tools/scan_replay.py .local/scan-repeat --run --percent 1
python tools/scan_replay.py .local/scan-confirm --run --percent 40
```

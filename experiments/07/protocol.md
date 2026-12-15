# 07 · 分层位图验证与复现

## 可证伪的问题

[实验 06](../06/README.md)的固定乱序输入有 99,978 个任务需要插进桶中间。如果只替换当前刻中间插入的处理方式，维持注册序、到期时刻和所有业务回调，投料尖峰能否落到 50 ms 以内？同时记录低活动、有序到期和高频卸载重建的退化。

[实现](../../chronon-scheduler/src/main/java/dev/chronon/api/schedule/TickScheduler.java)沿用 64 个时间槽。BITMAP 中能直接链接到桶首尾的任务仍走原路径。中间插入若恰好到期，在第 0 层设置注册编号对应的一位。第 k+1 层标记第 k 层哪些 64 位字非空。每次取任务从顶层向下查最低有效位，和桶首、堆顶按注册顺序合并，再执行回调。回调可唤醒或取消尚未执行的任务，每次都重新比较。删除时逐层清空标记。无序的远期任务仍可进入堆，位图不跨刻保存就绪任务。

注册表容量 C 从 64 开始按二倍扩展。位图深度为 ceil(log₆₄ C)，查找、置位和清位至多访问每层一个字。10 万活跃注册、未经历删除时，容量 131,072，三层共 2,081 个 long，另有 131,072 个句柄引用。假设每个引用 4 B，数组有效载荷约 528 KiB，未计对象头。注销清空引用。只在注册表满时按原顺序压实并重建就绪位，存活数超过容量一半时扩容。该次注册最坏需要扫描 O(C) 项。压缩对现存任务的相对次序无影响，堆和时间槽无需重新排列。

## 运行方法

本轮[宿主源码归档](sources.zip)用于离线校验。精确重建原探针请切到本轮标签。

Git 标签 v0.1.0-alpha.4。宿主构建与探针对应 c59ca80。Windows 11、Core Ultra 7 255H、约 15.4 GiB RAM、Oracle JDK 21.0.9。宿主为 Minecraft 1.21.1、NeoForge 21.1.228。原始数据目录的 environment.json 给出配置和哈希。正式库只有主动调用的 API。宿主运行器要求本机已接受 EULA 的独立服，仅在临时隔离实例加载测试探针。不要把 probe 装到游玩实例。

```powershell
# 仓库根目录，离线检查，重建统计和交互表
python tools/press_peaks.py experiments/07/results
python tools/wake_order.py experiments/07/replay

# 重测，输出路径必须是新目录
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:JDK21 = $env:JAVA_HOME
$env:CHRONON_HOST = (Resolve-Path ../ServerTest).Path
.\gradlew.bat check libraryTestJars :chronon-library:export
python tools/wake_order.py .local/round07-replay --run --bitmap
python tools/library_test.py .local/round07-host --press
python tools/press_peaks.py .local/round07-host
```

### 独立调度器

[ReadyOrder.java](ReadyOrder.java)使用正式 jar，在三个独立 JVM 中运行。G1，固定 512 MiB 堆。每种排列预热 10 批，正式测量 24 批，按批次和进程号轮换两种队列的先后顺序。每次唤醒后按注册序执行，预约八刻后的任务，七个中间空刻正常推进，再执行完工回调。每次回调检查自身编号与期望值，每批核对总数、注册量和待办。inject 为 wake 和 dispatch 之和。CPU 和线程分配覆盖整批，汇总中各段重复列出整批分配。middle 是由输入排列计算的中间插入数。

- 顺序、逆序、固定乱序分别测试 1,000、10,000、100,000 个句柄。乱序沿用 java.util.Random 种子 20261216。sparse 保持十万注册，每隔 1,000 个选一个，共 100 个任务乱序唤醒。
- churn 保持十万注册，每批替换最旧的 1,000 个任务并结算首次求值，按当前存活编号乱序唤醒全部。替换阶段单独计时，正式测量 200 批。预热也执行替换。按容量推导，样本 21 触发容量翻倍，样本 183 在同容量内压缩。编号从零开始。
- [先导记录](pilot.zip)含当时的代码和三组数据。先导每组只测了 180 批替换，没有覆盖样本 183。延长后重跑全部场景，正式汇总只含重跑数据。所有回调只有顺序校验和预约操作，不能外推整服负载。

### 宿主内核

[服务端探针](../../examples/press-mod/src/probe/java/example/press/PressProbe.java)沿用[上一轮输入与快照](../06/protocol.md)，在六个新进程中同刻跑 p 逐台、b 分桶、m 位图，轮换全部六种执行顺序。每档 64 刻预热、128 刻测量、8 刻排空。每 32 刻同步投料的两档分别取 24 次投料及 24 次完工。首个同步档按序，末档乱序。每个单元加工八个通电区间，使用相同的压机源码。仅计输入、通知、维护和结算，不含后续校验。逐台比较两套机器的库存、产量、电源、进度和运行标志，检查最早到期时间、两套回调数、注册数与待办。无后台队列。脚本用八刻延迟队列离线核对每行输入、产量和到期计数。

初始化和稳态分别统计。区间分位数使用最近秩。没有主动限速等待，JVM 停顿仍在样本内。三种路径共享进程和缓存，档位顺序固定，不具备随机化场景对照的解释力。Windows 的 CPU 时间量化到 15.625 ms，不能以零读数认定没有消耗 CPU。堆使用量是三条路径和世界合计。

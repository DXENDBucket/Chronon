# 06 · 试验设计与复现

[结果和边界](README.md) · [调度器](../../chronon-scheduler/src/main/java/dev/chronon/api/schedule/TickScheduler.java) · [宿主探针](../../examples/press-mod/src/probe/java/example/press/PressProbe.java) · [独立复现](WakeOrder.java)

## 对照方法

[实验 05](../05/README.md)暴露出大量同时到期的反例。本轮沿用 100,000 台逻辑压机、八刻配方、同一世界快照和相同的前七档输入。只改变调度器组织待办任务的方式，另加一档随机排列的同步投料。模拟内核为 Java 21。无其他内容模组，无真实方块实体，计时范围只覆盖投料和机器更新。

- 在六次全新启动的同版 NeoForge 独立服中，分别同时运行逐台、纯堆、分桶三套状态。p、h、b 依次指代三种实现。每刻轮换六种排列，各进程错开起点。因此每个输入刻在所有排列下各测一次。两套调度器来自同一 alpha.3 jar。堆模式保留原二叉堆算法，但共用新句柄布局及调度入口，不直接拿上一轮的墙钟数据作对照。
- 先检查生命周期，再单独计时初始化。每档顺序固定，预热 64 刻、测量 128 刻、停投 8 刻排空。同步档在偏移为 32 的倍数时给每台投入一件。新增乱序档按 java.util.Random 种子 20261216 生成固定的 Fisher–Yates 排列，三条路径收到相同的输入顺序。乱序只改变通知，回调仍应按注册顺序执行。
- 所有模拟都在 ServerTickEvent.Post 主线程执行，tick sprint 排除主动等待。不分摊到期工作，无后台队列。每刻在计时外逐台核对剩余时间、库存、产量、运行与供电状态，检查最早期限、队列长度、回调总数和总物料。回调顺序另由调度器差分和独立复现直接验证。探针不写世界，正式 jar 不含探针。
- 计时包含游戏进程的停顿，三条路径共享 JVM 和 CPU 缓存。校验本身可能预热缓存。场景顺序固定，乱序档最后执行，不能将两个场景的全部差异归因于顺序。setup 包含首次建表与首次求值。按组及合并汇总均使用最近秩分位数。CPU 时间和分配计数来自 ThreadMXBean，Windows 下 CPU 时间的粒度无法分辨每次短调用。used_B 为校验后整个进程的已用堆采样。
- 汇总中的 inject 和 finish 是相应同步档的子集。首个同步档标为 100000，乱序档以 shuffled_ 开头。原始文件包含预热和排空。报告脚本用独立的八刻队列逐行核对，不将未记录的机器状态误作可离线重放的数据。

## 实现依据

Varghese 和 Lauck 在 [1987 年的时间轮论文](https://www.cs.columbia.edu/~nahum/w6998/papers/sosp87-timing-wheels.pdf)中讨论了有限时间窗口内用环形槽组织定时器的方法。本实验独立实现 64 槽时间轮，用一个 64 位掩码查找最近非空槽。64 是本次设计选择，未调参。没有复用论文或其他模组的代码。

与原堆相比，每个短期任务只在能按注册序加入槽首或槽尾时直接挂入双向链表，操作为 O(1)。远期或中间插入走 O(log Q) 的索引堆，Q 为堆中项目数。堆中的远期任务保持原位，执行时合并堆与槽首。早唤醒先摘除旧定时器。重复通知仍合并。故保留了固定顺序，也留下了大量乱序唤醒时的退化路径。

## 复现命令

离线检查直接使用[本轮源码归档](sources.zip)。重新跑宿主或独立计时请切到本轮标签，后续版本的默认命令会运行新对照。

使用 Git 标签 v0.1.0-alpha.3。宿主代码和构建对应 f26ab63。Windows 11、Core Ultra 7 255H、约 15.4 GiB RAM、Oracle JDK 21.0.9、Minecraft 1.21.1、NeoForge 21.1.228。各自 environment.json 保存程序与 JVM 配置，宿主还包括世界、脚本和依赖哈希。宿主需要已接受 EULA 的本地独立服，测试只读其安装，在隔离副本中运行。禁止把 probe 装到游玩实例。

```powershell
# 当前归档离线校验
python tools/press_report.py experiments/06/results
python tools/wake_order.py experiments/06/replay

# 重建并实测，使用新的输出目录
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:JDK21 = $env:JAVA_HOME
$env:CHRONON_HOST = (Resolve-Path ../ServerTest).Path
.\gradlew.bat check libraryTestJars :chronon-library:export
python tools/library_test.py .local/round06-repeat --press
python tools/press_report.py .local/round06-repeat
python tools/wake_order.py .local/round06-replay --run
```

独立复现直接使用 dist 中的 jar，无需启动 MC。三次 JVM，按组轮换正序、逆序、乱序。每个规模和顺序预热十批，正式采样 24 批，堆和分桶轮换先后顺序。第一段仅调用 wake，第二段按注册序执行并预约八刻后到期，最后一段执行到期回调。回调仅检查顺序并返回期限。七个空刻正常推进。独立汇总的 inject 为前两段合计。CPU 和分配覆盖整个批次。heap_inserts 按唤醒排列中非两端插入的次数推导，只涉及第一段。独立程序的空回调成本不能外推为宿主或整合包耗时。

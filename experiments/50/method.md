# 50 · 前置负载对照与诊断方法

[结果](README.md) · [交互图](history.html) · [主组采集](../../tools/history50_runs.py) · [诊断采集](../../tools/history50_jfr.py) · [飞行记录器](Trace50.java) · [复算](../../tools/history50_report.py) · [事件分析](../../tools/history50_events.py) · [回归测试](../../tools/test_history50_report.py)

## 问题与依据

[第 49 轮](../49/README.md)的稀疏档，空槽直接返回的候选 B 比参考 A 每刻少分配 57.8%，但整刻均值上升 38.7%。前置阶段所有机器都空闲。A 在压机中调用供电查询超过九十万次，B 一次也没有。本轮只检验前置负载能否改变两版在相同后续输入上的差距。若有影响，再看停顿事件能解释多少。

[OpenJDK JMH 1.37 的独立进程示例](https://github.com/openjdk/jmh/blob/1.37/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_12_Forking.java#L46-L53)讨论不同基准在同一 JVM 中相互影响的风险。这里每个实验条件启动新进程，在进程内有意改变之前执行过的代码路径。Barrett 等人在 [Virtual Machine Warmup Blows Hot and Cold](https://doi.org/10.1145/3133876) 中使用变化点分析检验预热后的稳定性。本轮保留预热刻、相邻两次装料和分窗时序，没有应用其变化点算法，不将第二遍直接称为稳态。没有复用这两项工作的代码。

## 重算与实测

以标签 `experiment-50` 为准，工作目录为仓库根目录。离线用 Python 3.11 以上标准库。保留第 01、48、49 轮的来源文件、快照和清单。

```powershell
python -S -X utf8 tools/history50_report.py experiments/50 --output .local/check50
python -S -X utf8 -m unittest discover -s tools -p "test_history50*.py" -v
python -S -X utf8 tools/continuity.py --check
```

独立服沿用[上轮环境](../49/method.md)和[依赖准备](../48/method.md)。运行命令使用已有 EULA 的同版本服务端和本地依赖，在 `.local` 的新临时目录重建隔离实例。以下输出路径应为空缺，先跑完主组再做诊断，避免其他基准同时运行。

```powershell
python -S -X utf8 tools/history50_runs.py .local/new50/runs
python -S -X utf8 tools/history50_jfr.py .local/new50/jfr
python -S -X utf8 tools/history50_save.py .local/new50/save
python -S -X utf8 tools/history50_report.py .local/new50 --output .local/new50/results
```

采集基线 `c32409b`，Windows 11、Core Ultra 7 255H、16 逻辑处理器、HotSpot 21.0.9、Minecraft 1.21.1、NeoForge 21.1.228。JVM 使用 `-Xms1G -Xmx3G -XX:+UseG1GC -Dfile.encoding=UTF-8`。服务端参数、主机与产物哈希、实际顺序见[主组清单](runs/manifest.json)、[JFR 清单](jfr/manifest.json)和[保存诊断清单](save/manifest.json)。主组两个内容模组与计时探针逐一核对第 49 轮 jar 哈希。未绑定 CPU，未隔离其他应用。采集期间有读表与编辑，追加保存诊断期间有本轮的离线复算与单元测试。完整回归、浏览器和助手请求与计时隔开。跨轮只比较行为、峰值位置和变化方向，不合并延迟样本。

## 四个条件

同一[快照](../01/results/snapshot.zip)，和平超平坦、16 个强加载区块，模拟与视距均为 6。无玩家和其他内容模组。第 60 个服务端刻在计时前按[原顺序](../49/Bench49.java)一次放置 4,096 台机器、同数漏斗、两倍木桶与东侧红石块。真实方块实体逐刻运行，按正常 20 TPS 限速。A 原样先查供电，B 仅在输入槽空时提前返回。两者成功出料时都会在回调后复查供电。

| 条件 | 实现 | 60 至 283 刻的前置负载 | 后续 320 刻 |
|---|---|---|---|
| AI | 原始 A | 全空 I | 连续两遍相同稀疏输入 |
| BI | 空槽返回 B | 全空 I | 同上 |
| AF | 原始 A | 全满 F | 同上 |
| BF | 空槽返回 B | 全满 F | 同上 |

表中的 I 代表 idle，F 代表 full。前置均为 224 刻。F 每台直接装入 28 件，全部交付 114,688 件，I 无原料。正式比较只取两种历史共有的稀疏负载。在换档时对全部机器核对位置身份、启用状态、供电块、无未完成工作、输入与漏斗清空以及输出槽位，取走全部成品。每遍稀疏段选择 `i * 1597 % 4096 < 64` 的同一批机器，直接放入每台 20 件，八刻一批。第一遍完全保留上轮的稀疏段，第二遍原样再投料一次。上游与漏斗皆为空，所有漏斗照常运行。

| 服务端刻号，含首尾 | 分段 | 每个进程的稀疏段产量 |
|---|---|---:|
| 284–347 | 第一遍预热 | 512 |
| 348–443 | 第一遍正式 | 768 |
| 444–507 | 第二遍预热 | 512 |
| 508–603 | 第二遍正式 | 768 |

每次换档都实际清空并重新投料。读取保存状态、取消和事件副作用边界沿用[第 49 轮验收](../49/README.md)。本轮每刻核对输入位置、尝试、完工数、事件位置的有序指纹。每个阶段末再做库存核对。两遍各 160 条记录与[第 49 轮原始参考](../49/runs/0A.csv.gz)按相对刻逐一核对事件结果。指纹有碰撞可能。按每台每八刻交付一件、各交付 20 件、所有机器末态检查推断有料轨迹。没有在主组逐台插入额外读操作。[查询次数](exposure.csv)按代码与上轮的独立计数推算，仅统计压机内部的调用点。

所有进程第 60 至 300 刻记录三个维度进入方块实体更新，301 刻起一个。两种历史的机器可见状态、目标刻号和输入一致。堆状态、分配历史、区块脏状态、编译、最近访问的数据与系统负载可能不同。实验操纵的是整段机器负载，不能只归因于某个方法是否被编译。

## 统计

四组启动次序分别为 `AI BI BF AF`、`BI AF AI BF`、`AF BF BI AI`、`BF AI AF BI`。每个条件在四个位置各出现一次，组内 12 种有向相邻组合各一次。每一组给出两条 A−B 配对差。计算 **(AF−BF)−(AI−BI)**，正值表示先满载时 B 相对 A 获益更多。同时保留实现各自的历史差，防止把 A 的退化误读为 B 的改善。两遍来自同一进程，四组才是独立重复单位。

沿用[计时探针](../49/Hooks49.java)的 `tickServer` 入口至返回。计入整刻模拟、事件、刻内实际等待，排除主动限速、首次建场、换档装料、阶段末审计、写行和关服。方块实体段已含在整刻内。按最近秩取分位数，单组 96 刻 P99 即最大值。合并表用每条件每遍 384 个正式刻重新计算。窗口图每 16 刻一格，含两批同步完工。另按[有无完工](events.csv)拆分。保留慢刻，未按表现选择进程或删除时间窗。

逐刻 CPU 与段首至段尾 CPU 来自主线程计数器，后者包含刻间工作。读数粒度较粗。分配字节只含主线程，堆峰值为刻末采样。每遍正式期从零开始，将单刻墙钟减 50 ms 后累加，低于零归零，另检查连续三个完整的、互不重叠的 20 刻窗口均值是否都严格超 50 ms。剩余 16 刻保留在整段统计。队列只记录主循环首尾与 TickTask 完成数，不代表其他线程池。没有加载新地形或测试长期容量。

## 诊断进程

每个条件另跑一个 JFR 进程，保留同样的输入、限速、内容模组和逐刻核对。通过临时源码在第 30 刻启动记录，建场前即已开启。每刻墙钟起止外侧加一对 JFR 标记。只在临时目录生成完整飞行记录，归档相对时间、事件类别和必要的方法与编译字段，不含路径、调用栈和命令行。数据丢失、漏标或计数不符即报错。分析只在同一个进程的 JFR 时钟内求交。墙钟和标记宽度的最大差在[诊断表](diagnostic.csv)中列出。

- 按 [OpenJDK 21.0.9+7 的编译事件](https://github.com/openjdk/jdk21u/blob/jdk-21.0.9%2B7/src/hotspot/share/jfr/metadata/metadata.xml#L600-L611)记录编译编号、层级、结果、OSR 和方法名。按完成时刻归段，刻间事件标为 `inside=0`。进入首个标记之前为启动期。重点方法覆盖压机、供电、漏斗和方块实体派发。不同进程的编号不能互相连接。
- [Deoptimization 事件](https://github.com/openjdk/jdk21u/blob/jdk-21.0.9%2B7/src/hotspot/share/jfr/metadata/metadata.xml#L660-L671)表示运行时探测到可能引起去优化的情况。保留原因、动作和字节码位置。同一进程按编译编号关联，记录关联到关注方法的其他帧。该事件本身没有给出停顿时长。编译事件也无法证明每刻都执行了哪一版机器码。
- [逐刻重叠](overlap.csv)对 GC 顶层暂停、进入安全点、在安全点执行的 VM 操作、主线程至少 100 μs 的 park、sleep、监视器等待或竞争裁剪到刻区间，合并重叠后计算。GC 已包含在 VM 类别内。编译期间与墙钟重叠不能直接扣作停顿。没有覆盖操作系统抢占、所有短等待或硬件计数。四个诊断进程不参加主组速度排名。

### 从编译编号定位分支

在 jBI 的第 284 刻，编译编号 18162、18199、18204 的编译入口分别为宿主方块实体派发、模组压机回调和 `advance` 本身，去优化事件里的方法均为 `advance`。用以下命令从本地依赖重建相同内容 jar，核对原始字节码位置。临时目录随命令结束清理。

```powershell
@'
import json, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, "tools")
from guard49_contract import build, lab
jars = json.loads(Path("experiments/50/runs/manifest.json").read_text())["jars"]
with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
    for mode in "AB":
        jar = build(Path(temp), mode)
        assert lab.digest(jar) == jars[mode]
        print(mode, flush=True)
        subprocess.run([lab.BIN/"javap", "-p", "-c", "-classpath", jar,
                        "example.line.StonePress$Machine"], check=True)
'@ | python -S -X utf8 -
```

B 的 `advance` 偏移 11 调用 `ItemStack.isEmpty`，14 是决定是否返回的 `ifeq`。A 的 58 与 B 的 76 都是比较进度与 8 的 `if_icmpge`。上述对应只解释该版本字节码中的分支语义，未读取运行时生成的汇编。

### 追加区块保存诊断

在主组发现峰值集中后，核对[上轮 A、B 原始数据](../49/runs/manifest.json)和本轮各进程第一遍正式期最大值。用[单独启动器](../../tools/history50_save.py)和[保存探针](Save50.java)各跑一次 AI、BI，保留原生保存节奏，不启用 JFR。每次在主线程计时范围内进入、返回 `ChunkMap.save(ChunkAccess)`，记录相对该刻起点、区块坐标、耗时和布尔值。检查同一线程、无嵌套、与方块实体段分开、区间无交叠且落在本刻内。未覆盖刻外和关服阶段。

[逐刻汇总](saving.csv)保留有调用的刻及 403 至 407 刻，合计包含返回 false 的调用。剩余项等于墙钟减方块实体段再减保存调用合计，包含记录行的成本。返回 true 只表示宿主方法的结果，后续异步处理、文件同步、持久性均未跟踪。诊断进程的保存成本无法从主组数据中直接扣除。

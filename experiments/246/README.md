# 246 · 把原有检查放晚几十微秒

[预案](Plan.md) · [服务端变换](Handoff.java) · [采集](../../tools/handoff246_runs.py) · [复算](../../tools/handoff246_report.py) · [版本和文件指纹](runs/manifest.json)

**改动一次交接，末档时原先排了数千项的通道已经空了。** 三对八地整服全程均值都下降，全程 P99 却全部上升。原生工厂逐刻一致，宿主推进的历史不同。保留为因果实验，不能直接作为兼容优化。

## 只动一个位置

在 Java 1.21.1 实服本机字节码中，MinecraftServer.y 在刻后给出临时截止 ao，先使 ap 为真。v_ 先执行 bph.bB，随后进入可执行任务的等待。bB 在 B 为真时继续。B 把 bv 的布尔结果写回 ap。bv 先试普通任务，再根据 sprint 或 bu 给出的资格尝试各维度 aqs.d。bu 在非嵌套运行时按 ap 选 ao 或普通截止 an。ad.d 经默认 ad.c 调用 System.nanoTime。一次空返就可能使下次检查从有余量变成已过期。

只在主线程、第一段 bB、三个已绑定 main 通道的原始整批完成续调中登记一次身份。下一次同通道原版 aqe.b 执行时认领，正常返回时向自己的请求发布一个 volatile 位。仅在下一次原有 B 前，若 an 已到、ao 尚有至少 2 ms 且返回还不可见，A 等它或等到停止阈值 50 μs。B 也安装身份和记录钩子，直接走原检查。两边均不加一次服务机会，不主动执行排序器，不动优先级、取消、卸载队列、限速、保存和判断式。短等全算入耗时。阈值在循环内检查，抢占可令实耗超出。检测到绑定或重入问题、计得的等待跨越 ao 就停用并拒收。没有硬实时保证，也无法防止最后一次读钟后被抢占。

## 真实双客户端，正常 20 TPS

第 214 轮相同快照、227 铜路复用、视距和模拟距离 6。预热至少 520 刻，正式 768 刻包含 128 空闲和每 16、8、4、2、1 刻一次的五档，各 128 刻，共 248 条服务端传送。核对两进程、指令、执行日志和实物。再在线 768 刻，之后合并为 1537，单列关服。正式段从一次循环到下一次，扣主动限速，包含刻间工作、真实等待和探针。

| 场景与运行顺序 | 全程均值 B → A ms | 全程 P99 B → A ms | 超 50 ms 刻数 B → A | 末档均值 B → A ms | 第 768 刻待选 B → A |
|---|---:|---:|---:|---:|---:|
| 八地 0 AB | 38.65 → 29.63 | 69.60 → 85.09 | 254 → 112 | 49.94 → 10.00 | 5730 → 0 |
| 八地 1 BA | 33.24 → 28.08 | 65.54 → 75.82 | 161 → 106 | 49.94 → 9.72 | 3520 → 0 |
| 八地 2 AB | 38.10 → 29.71 | 72.84 → 88.68 | 246 → 110 | 49.90 → 10.93 | 5373 → 0 |
| 两地 0 BA | 10.88 → 11.92 | 50.13 → 50.69 | 9 → 17 | 3.30 → 3.39 | 0 → 0 |

[配对](pairs.csv) · [完整间隔](timing.csv) · [分档耗时、主线程 CPU、周期、分配、载荷、收发和未归入刻体的时间](pressure.csv) · [最长单刻](slow.csv) · [分段](sections.csv) · [32 刻窗口](capacity.csv)。八地 B 有 13 个窗口越过 1600 ms，A 为零，两边都没有整档连续四窗越界。B 从第 640 刻末的 4863、2637、4521 项继续增长。达到预算不能证明跟上了生产。最长恶化见 0ARM 第 178 刻，480.425 ms 中玩家段 465.125 ms。两地 A 一次也没进入短等，不能把此对退步归因于自旋。

## 是前面的服务改变了后面的工作

[检查](gates.csv)中 A 八地正式段进入 4420、3762、3898 次，合计分别 80.71、64.56、65.67 ms。单次最长 396.8、66.3、80.7 μs。joined 表示返回已可见，ok 仅表示紧接的 B 成功，可以来自其他任务。0ARM 的 4187 次 joined 里有 13 次检查仍失败，233 次 miss 中有 209 次检查却成功。禁止拿这个布尔值当作续批完成。

三台 A 的**末档都没有再短等**。第 640 刻末已经清空。末档各派发 FULL 1008 项，B 都为零。A 每次 2128 个批次，选中至首项运行合计 70 至 90 ms，B 的 131 至 134 批却合计 6345 至 6360 ms。末档卸载段由 45.66 至 45.85 降到 2.38 至 2.84 ms/刻。扣除刻体外的主动限速后仍有 4.02 至 4.46 ms/刻在 A 的刻体外，B 约 0.6。统计范围不能截在刻体。

[已入队工作](progress.csv) · [等待与在途](debt.csv) · [选择](dispatch.csv) · [逐工作](opportunities.csv) · [FULL](service.csv) · [占用](leases.csv) · [收尾](drain.csv)。正式入队到选择最长由 18.96 至 33.95 秒降至 214 至 286 ms。最后失败由 1045、912、988 提前到 600、626、600，正式入队最后回应由 1047、914、990 提前到 767。主通道另查至 1536。每服 1537 段仍有 1521 次移除、289 次世界卸载、1232 次接受保存。失败时引用与影子账本未出现不符。个别原子引用操作与记账点之间有并发，race 一列保留，不能据此还原每次并发的唯一先后。

## 同一工厂不意味着同一世界

每服 [40,960 件全部进入实物](stock.csv)，96 波、98,304 次检查、1,806,336 次铜路探测。逐刻核对所有计数和事件摘要。没有移除物品或宿主任务。A 实际处理了更多原版工作。正式段接受保存 B 为 11936 至 23977，A 为 33259 至 37087。[区域文件](channels.csv)中 A 头部应用层写返回约 289 至 339 MB，B 约 101 至 218 MB。另有正文、尾段和关服写入。写返回不证明设备落盘。载荷字段只覆盖已记的工厂载荷，不代表全部内存流量。

[首个差异与同臂对照](differences.csv)保留了反例。0ARM 和 0BRM 第 1 刻洗牌顺序指纹已有差异，0BRM 和 1BRM 亦如此。前一对第 131 刻候选集合指纹不同，第 132 刻实际模拟量 188 对 172。末档每刻仍各模拟 163 个，三对洗牌候选足迹却有 111、111、110 刻不同，首次均在 642。连续 A/A 两组为 0，B/B 为 2 和 3。**候选集合不等于实际模拟集合**。1ARM 全程模拟 141167 区块刻，1BRM 为 145337，另两对方向相反。各自按实际到达重放选择和回复都通过，无法证明相同输入跨 JVM 锁步、随机状态一致或陌生模组回调等价。故不进入玩家路径。下一步查关探针对照、原始预算、续批身份与实际模拟坐标。

## 复核与回退

Java 21，合法本地缓存和 214 快照条件同 [245](../245/README.md)。移除实验 agent 可完全回退。

~~~powershell
$ErrorActionPreference="Stop"
$dir=".local/handoff246-test"
$jdk=Join-Path $env:ProgramFiles 'Java/jdk-21/bin'
$export="java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
& "$jdk/javac.exe" -proc:none --add-exports $export -d $dir experiments/246/Handoff.java experiments/246/HandoffTest.java
if ($LASTEXITCODE) {throw 'compile'}
& "$jdk/java.exe" --add-exports $export '-Dhandoff246=true' '-Dprobe246=true' -cp $dir chronon.live.HandoffTest
if ($LASTEXITCODE) {throw 'race'}
python -S -X utf8 tools/test_handoff246_report.py
if ($LASTEXITCODE) {throw 'report'}
python -S -X utf8 tools/test_dispatch245_report.py
if ($LASTEXITCODE) {throw 'replay'}
Get-Date -Format T
python -S -X utf8 tools/handoff246_report.py experiments/246 --output .local/review246
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/handoff246_runs.py .local/results-new246/runs .local/new246 $mc $jar $version --reference .local/loop214a/seed --port 25746
python -S -X utf8 tools/handoff246_report.py .local/results-new246 --output .local/results-new246
~~~

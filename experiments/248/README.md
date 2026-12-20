# 248 · 让两名生存玩家走过真正触发短等的路径

[预案](Plan.md) · [额外服务端 agent](PlayAgent.java) · [采集](../../tools/play248_runs.py) · [复算](../../tools/play248_report.py) · [生存记录](runs/play/) · [同快照对照](runs/relay/) · [每次启动的激活量](boots.csv)

**同一个 Demo 12 的两个真实游戏客户端通过断线重连、离线提货和冷启动。** 已有安装器只在仓库 .local 内的临时目录安装，沿用 11 个独立编译的原生模组。额外挂钩只给隔离服务端，不改安装器、启动路径、玩家版本与存档。没有在用户目录额外分发副本。

## 可以看到与可以提货

两次启服实际进入短等 243 和 109 次，合计 3.930 和 2.904 ms，最长一次 92.2 和 124.8 μs。这里含整个进程，不按玩家动作归因。这是带诊断的功能回归，不用于推测性能。原 [238 验收器](../../tools/client12_report.py)重新检查配置、账本、实物、交互、诊断序号、观察期未重新发票、背包、区块和重开。保留 [离线读数](runs/play/data/offline.png)、[提空](runs/play/data/delivered.png) 和 [冷启动后的实物建造](runs/play/data/built.png)。

| [主世界游戏刻](arrivals.csv) | 发起 | 传送 | 核对坐标 | 玩家票入口 | 发送入口 | 已开始方块模拟 |
|---|---:|---:|---:|---:|---:|---:|
| 乙到东厂 | 424 | 426 | 428 | 427 | 427 | 430 |
| 乙跨维度返回 | 2537 | 2539 | 2541 | 2539 | 2540 | 2541 |
| 甲到已活动东厂 | 2571 | 2573 | 2575 | 未见新增 | 2574 | 2573 |
| 甲返回西厂 | 3115 | 3117 | 3119 | 3118 | 3118 | 3119 |

表中为服务端探针，包括命令周围的世界时钟、单独的实际位置条件与原有发送路径。不是客户端渲染时刻。第 2543 刻端口 6 同时有 now=LIVE、state=CHUNK、fresh=STALE、ready=-1，上一波为 2536。第 2544 刻本地检查首次遇到满桶。西厂卸载后，第 2632、2640 刻东厂依次从 0、4 号仓提走石砖。重连、冷启动仍是最后一笔 2640，库存均为 0。第一件由 4 号口拿到。甲乙各放下一块，第三块随乙背包保存，冷启动后由乙继续砌入工厂。

[观察处理](handlers.csv)首请求分别 8.706、9.620 ms。第一服余下 49 次 P50 为 214.1 μs，P95 为 341.1 μs。冷启动后余下只有 2 次。没有测到首个渲染帧或人工反应时刻。Windows 隔离桌面，两个离线身份共五个客户端会话。测试由脚本发键鼠，控制台辅助定位、准备原料和核查条件。没有两名真人参与。

## 不依赖客户端的反例

用 [237 验收器](../../tools/relay237_report.py)重新检查另外 10 次独立服启动。控制台建场、明确加载和撤票，关闭观察入口、空闲、反复观察三臂均从同一检查点开始，第 272、288 刻依次由端口 6 从仓 4 提走深板岩砖、从仓 0 提走石砖。三种观察强度的原生末态和恢复核对一致。disabled 指关闭观察，不关闭交接。未通过玩家键鼠重复这一组三臂。

另验双方争末件、旧配置拒绝、过滤、红石锁、断路、满桶、未加载及恢复。第 222 轮第 296 刻的同波 1→2→1 在这里是[第 320 刻](wave.csv)。从 [resume 逐条记录](runs/relay/data/resume.txt)校验两项连续派发和各自中间数值。resume、restart 虽挂上了交接代码，实际短等均为零，不能声称这一波直接与短等重叠。这只验证记录内的库存和事件，无法推断任意比较器电路等价。

正常停服和按已确认检查点恢复通过。没有证明突然断电时玩家、原版区块和独立账本原子提交，也没有覆盖任意第三方模组、整合包或所有随机分支。回退只需移除 PlayAgent，主安装器本来就不含实验。

## 复核

已有数据使用前两条。重测需要前述 Java 21、合法本地客户端和资源、Windows 隔离桌面与仓库已有 Demo 12 发行物。两个采集命令分开执行，输出落在全新目录。

~~~powershell
python -S -X utf8 tools/test_play248_report.py
python -S -X utf8 tools/play248_report.py experiments/248 --output .local/review248
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/play248_runs.py play .local/results-new248/runs/play .local/new248-play $mc $jar $version --port 25748
python -S -X utf8 -u tools/play248_runs.py relay .local/results-new248/runs/relay .local/new248-relay $mc $jar $version --port 25748
python -S -X utf8 tools/play248_report.py .local/results-new248 --output .local/results-new248
~~~

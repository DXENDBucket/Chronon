# 251 · 提交者代做一次续选，谁还跨刻

[预案](Plan.md) · [实现](Borrow.java) · [小例](BorrowTest.java) · [采集](../../tools/borrow251_runs.py) · [复算](../../tools/borrow251_report.py) · [版本与原始记录](runs/manifest.json)

**淘汰只在邮箱空闲时接手就能解除积压的假设。** 第 641～768 刻，A 实际代做的 493 批全部当刻开始，但另有 128 次在提交中没获得执行权，其中 126 次跨界。两次因队头不对让回也跨界。B 同档进入直接提交线程池分支只有 16 次，另有 109 次没得到执行权。不能把 A 的 493 当成 B 中原本就可以挽回的 493。

## 只在自己的队头执行

本地 1.21.1 原版 aqb 构造 main 时，invokedynamic 绑定 bph.i(Runnable)，入队再 unpark。它与可能在调用线程运行的 execute 有重要区别。只对已绑定端口且正在主线程首段 bB 的正常回执，记录 aqe.a(aqd,bpj) 送到 bpk 的实际第 3 级消息对象。bpk.i 已用 CAS 获得执行权、普通截止已到、临时余量至少 2 ms 时，A 代原池调用原 bpk.run 一次，B 提交原池。承接 [246](../246/README.md) 的原版 B 检查与身份追踪，双方均删除忙等。

- bpk.run 最多取一个消息，退出和异常路径清执行位，再按原规则调度。内层再提交原样交还工作池。bpm$a 使用四条并发 FIFO，只有这个 CAS 持有者消费。按原顺序检查各队，空观察后不回看，后到高优先级消息可留到下一次。首个非空头部若非本对象则本次空回，未取走、未递减、未改排，原 run 释放再调度。这会多一次探测和可能的重调度。只在匹配时取走并验证同一对象，沿用原计数、原优先级、整批包装和回执。遇到任意可并发移除的队列不能这样用。
- [JDK 21 Executor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executor.html) 允许调用方执行，[ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html) 的 peek 不移除头部。这里控制的是排序器消息的线程归属。拒绝异常不得被上层重试为第二次执行。内联期间进入实际任务、发生重入、超过临时期限都会拒收。该保护依赖本版本字节码和现有负载，无法保证任意外部包装器、线程局部状态或操作系统抢占的等价性。
- [前人机制对照](../../docs/progress-prior.md)里 C2ME 1.21.1 和 Moonrise 1.21.1 会改变有效优先级。这里保持各自历史中已生效的优先级，只测试让排序器获得一次运行机会。借鉴 Folia 1.21.4 分开记录归属及实际服务。没有复用项目代码。

## 有工作且投递已返回也能错过

[提交资格和实际服务](owner.csv) · [绝对时间与反例](handoffs.csv) · [分段](segments.csv) · [选择回放](service.csv)。正式段 A 代做 1,888 次共 13.421 ms，最长 145 μs，含 8 次空选。1,880 次非空中紧接的原版检查服务首项 507 次，同刻共 1,879 次。第 526 刻 19374 后代做 16.8 μs，所有投递在原检查前已返回，检查成功，结束还有 4.2218 ms，19377 仍跨刻。这是比 250 的 published 更强的反例。ready 意味着批次 listen 不晚于检查入口，另用线程内调用顺序验证代做路径。busy 仅指当前提交未进入已获权的 execute 分支，不能据此证明另一个线程当时在做有用工作。正式段 busy 1,157 次，其中 472 次续批跨刻，11 次让回有 3 次跨刻。

| 双客户端八地，先 A 后 B | B 观察 | A 代做 |
|---|---:|---:|
| 768 刻均值 / P50 / P95 / P99 ms |39.43 / 47.23 / 62.60 / 124.05|39.95 / 47.45 / 60.90 / 80.05|
| 超 50 ms / 32 刻越界窗口 |270 / 4|259 / 2|
| 每刻 CPU ms / 分配 MB |32.98 / 48.85|35.91 / 53.82|
| 主通道正式入队 / 其中 FULL |28585 / 9008|25380 / 8173|
| 第 768 刻待选 / 在途 / 最后回执刻 |3833 / 2 / 1005|819 / 4 / 819|
| 末档均值 / 卸载阶段 ms |49.92 / 29.59|49.91 / 44.58|
| 正式段卸载队列取出 / 接受保存 / 世界卸载 |83591423 / 28143 / 8386|112405580 / 24570 / 7600|

[进度](progress.csv) · [积压](debt.csv) · [分档](pressure.csv) · [容量](capacity.csv) · [代数](epochs.csv) · [卸载](budget.csv) · [坐标](places.csv)。两边均没有四窗连续越界，仍留下积压。第 214 轮口径、227 铜路坐标、预热至少 520 刻、双人 248 次传送与停发后在线 768 刻同 [249](../249/README.md)。生产事件逐刻一致且实物 40,960 件。正式段模拟成员有 160 刻不同，末档成员全同但候选成员有 48 刻不同。两服各一份带重追踪的观察，A 末档进度提高仍未解除压力，不能据此估算无诊断的毫秒收益。下一步测不要求提交者取得执行权的等待和独立计时对照。原版和玩家世界不变。

## 复现

```powershell
$bin = "$env:ProgramFiles/Java/jdk-21/bin"
$ex = "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
& "$bin/javac" -proc:none --add-exports $ex -d .local/check251-java experiments/246/Handoff.java experiments/251/Borrow.java experiments/251/BorrowTest.java
if ($LASTEXITCODE) {throw "compile"}
& "$bin/java" --add-exports $ex -D"handoff246=true" -cp .local/check251-java chronon.live.BorrowTest
```

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/borrow251_runs.py .local/results-new251/runs .local/new251 $mc $jar $version --reference .local/loop214a/seed --port 25751
python -S -X utf8 tools/borrow251_report.py .local/results-new251 --output .local/results-new251
python -S -X utf8 tools/borrow251_report.py experiments/251 --output .local/check251
```

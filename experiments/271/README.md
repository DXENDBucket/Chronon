# 271 · 把区块排序交给获得邮箱执行权的线程

[事先问题](Plan.md) · [执行器](Inline.java) · [移动观测](Correction.java) · [环境](runs/manifest.json) · [执行统计](executor.csv) · [分段服务](service.csv) · [正式期回执](drain.csv) · [位置与操作](gate.csv)

## 改动与回退

[251](../251/README.md) 只在主线程提交续选且自己恰好是队头时接手。邮箱忙时会错过大部分机会。[253](../253/README.md) 等待反馈能改变进度，但主线程恢复时间没有可靠上界。这里直接改变排序器在每一次收到控制消息时的执行方式。无需额外等待、改动卸载回调或重写服务预算。

- 本机 Minecraft 1.21.1 的 ChunkMap 构造器 aqb 在 373 调用 aqe 构造器。只替换该调用中的 Executor。保留目标端的生成、主线程与光照队列，其他排序器与任务执行器不变。作用于三个维度。控制服用原池。
- bpk.i 用原 CAS 争用执行权，胜者调用原 bpk.run。每次仍由原邮箱按四级队列选消息，释放后再尝试争取。若同线程在本次返回前重新取得自身的执行权，用线程局部标记在本次返回后循环，避免递归。竞争线程可以在释放之后先赢。没有把忙邮箱视为空闲，也没有去抢已经投递给别人的任务。这个设计依赖本版本的单一自投递邮箱，额外的同步重入、线程局部上下文和无界连续到达都构成风险。
- 若控制任务内部抛出拒绝异常，包装后向外传播，防止上层当成未执行再投一遍。若已经领到下一次执行权，尝试把该次交回原池，出错样本一律拒收。诊断在原包装任务体的入口检查同线程重入。这个检查不覆盖任意第三方回调。[独立测试](InlineTest.java) 包括十万轮自投递、四万次并发输入、异常和重入。单次触发并不提供时长上界。
- 移除启动代理即可整个回退。只改变隔离服。两边都用 [263](../263/README.md) 的写入受控空区 E 和 [268](../268/README.md) 的真实操作。未绕过位置确认，也未替客户端重试。封闭世界以外仍有 [262 的迟到写](../262/README.md) 反例。

[Java 21 Executor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executor.html) 允许调用线程执行。[Guava 33.2.1 SequentialExecutor](https://github.com/google/guava/blob/v33.2.1/guava/src/com/google/common/util/concurrent/SequentialExecutor.java) 将串行消费和底层执行者分开。这里保留 MC 自身的互斥与优先级，没有引入第二个 FIFO。[C2ME 1.21.1 d06faf73](https://github.com/RelativityMC/C2ME-fabric/blob/d06faf730725ac2e5874d694ccb28412eb655328/c2me-base/src/main/java/com/ishland/c2me/base/common/scheduler/SchedulingManager.java#L155-L196) 会在同步加载目标变化后更新周围任务优先级。这里固定排序规则，研究执行权交接。在实验服未运行这些第三方替代路径，未复用上游代码。

## 逐批重放

保留 [245](../245/README.md) 的原消息、坐标、注册级别、搬移、选批、包装、发送、执行、回复与 allOf 跟踪，用其独立解析器重放主线程通道。删除持有者代际关联，FULL 号用本次消息序号，未使用身份哈希判断相等。采样刻由 Visit 标记，0 为正式标记前，1537 代表在线恢复窗口以后的收尾。按原始到达顺序核对最小等级、同级先后、整批和回复，无权把两个进程的到达历史看成相同。

|服|全程任务 / 批次|正式提交|停发尚未回复|其中 FULL|最后正式任务回复刻|末档回复 / 选批|
|---|---|---:|---:|---:|---:|---|
|原池 0EM|15,686 / 10,617|14,883|4,370|134|934|284 / 130|
|直接 1EM|46,938 / 46,197|46,135|0|0|767|2,510 / 2,262|

第 768 刻结束，原池有 4,368 项已入队未获选，待回复任务最老已过 303 刻。直接执行服第 640 刻仍有 410 项未回复，下一档在继续接收 2,100 项的同时回复 2,510 项。不是每个阶段都能无积压。这里的回执只针对 ChunkMap 主线程通道，不等于所有持久化都已完成。两服关服前验证了所有记录到的回复。

## 所得与代价

|服|完整均值 / P50 / P95 / P99 / 最大 ms|超 50 ms 刻数|CPU ms/刻|分配 MB/刻|停发后 GB|七站 get 总 ms|建成 / 先前已确认又被挡 / 早于模拟建成|末档卸载|
|---|---|---:|---:|---:|---:|---:|---|---:|
|0EM|40.31 / 48.92 / 58.81 / 78.76 / 206.18|265|37.48|55.54|14.67|116.75|3 / 4 / 2|0|
|1EM|28.83 / 28.39 / 56.73 / 66.18 / 84.24|151|27.10|36.02|0.23|92.06|5 / 2 / 5|1209|

[完整服](trial.csv) 的 768 个间隔里，卸载处理共少花 12.073 秒，刻间非限速工作却多 3.705 秒，整服净少 8.815 秒。原池第 513～640 刻四个窗口都超过 1,600 ms。最后 128 刻，原池 45,652,494 次 scheduleUnload 入口、零次实际卸载，直接服 2,567,379 次入口、1,209 次卸载。正式期实际卸载 3,363 → 16,906，模拟区块次 128,401 → 142,245，出站 32.20 → 51.59 MB。两服保持 [40,960 件实物](stock.csv) 和原工厂事件折叠值。完整 214 计时只扣主动限速，CPU、分配取自主线程，停发后保持双人在线 768 刻。

进程全程，直接服有 1,623,900 次外层执行，共运行原邮箱 1,819,339 次，最长连续 212 次。构建执行器的线程承担 1,333,972 次，墙钟合计约 708.20 ms，含部分探针、启动与停服，不能再加到完整间隔上。没有检测到执行异常或世界任务同步重入。跨进程任务量大幅变化，不能断言固定一项任务就能获得相同比例的加速。按到达历史核验排序正确，也不保证不同历史对世界无影响。

[位置修正](positions.csv) 另有一个反例。两服第一次绕行包括返回原点，合计有 13 次进入移动过快修正，输入横坐标和服务端实际横坐标完全相同，服务端本轮起点仍在上一站。第 129 刻的 (32,0) 就比较了 522.5 与 10.5。**六次未建成操作所等待的编号，无一是这 13 次直接发出的位置编号。** 只修正移动起点不能保证建成。下一轮加查碰撞分支的原始输入。未改网络判断。

**保留提交线程直接执行排序的研究路线。** 已有一对实服用原队列核对到回执，值得在关闭逐消息诊断后继续。不能用这一对确定净收益、最坏延迟或玩家世界兼容性。

## 复现

在仓库根目录，使用与 [270](../270/README.md) 相同的本地输入。先独立测试，再启动两个隔离服。最后一行单独复算归档。

```powershell
$jdk=Join-Path $env:ProgramFiles 'Java/jdk-21/bin'
$e="java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
& "$jdk/javac" -proc:none --add-exports $e -d .local/check-inline experiments/271/Inline.java experiments/271/InlineTest.java
if ($LASTEXITCODE) {throw "compile"}
& "$jdk/java" --add-exports $e -cp .local/check-inline chronon.live.InlineTest
if ($LASTEXITCODE) {throw "test"}
```

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/inline271_runs.py .local/results-new271/runs .local/new271 $mc $jar $version --reference .local/loop214a/seed --port 25271
python -S -X utf8 tools/inline271_report.py .local/results-new271 --output .local/results-new271
python -S -X utf8 tools/inline271_report.py experiments/271 --output .local/check271
```

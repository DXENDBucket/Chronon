# 241 · 已经取消，为什么又等了二十秒

[预案](Plan.md) · [观察器](Dependency.java) · [驱动](../../tools/layer241_runs.py) · [复核](../../tools/layer241_report.py) · [全部等待](dependencies.csv) · [长等待](long.csv) · [原始记录](runs/manifest.json)

**先定位生成结果的生产者。** 本次所有超过 1 秒的等待都在区块 FULL 层。跨停发时点的 13 次等待中，续调提交入口至重新运行最多 197.1 μs。仅调整这个续调的优先级没有足够大的直接收益。此结论不包括生成层内部的排队时间。

## 原版实际选中的对象

沿用 [236](../236/README.md) 的同快照两客户端斜坡。1.21.1 的 apy 调用 aqn.a 后把需要等待的具体 Future 加入正在处理的层。记录对象身份、源持有者与 dvz 的原版序号。在 runUntilWait 返回时用同一个引用匹配本次等待。对原有 thenRun 的目标 aqb.c(apy)、随后提交到生成调度的 aqb.a(apy) 和下次进入 apy.a 取时。不增加完成监听器，不替换调度对象。只在每个间隔边界读已追踪的普通 CompletableFuture 状态。

| 实服 | 追踪到的等待 | 超过 1 秒 | 跨停发的长等待 | 末档同一批失败持有者 | 128 刻失败总数 | 撤去输入后最后失败 |
|---|---:|---:|---:|---:|---:|---:|
| 八地 0RM | 917 | 19 | 12 | 13 | 56,559,468 | +228 刻 |
| 两地 0HM | 0 | 0 | 0 | 0 | 0 | 无 |
| 八地 1RM | 11 | 1 | 1 | 1 | 55,758,838 | +156 刻 |

- 追踪范围仅包括与打开的卸载回调有认领关系的任务，两地为零不能理解为没有生成工作。任务、等待、认领、失败持有者四种计数不相等。本轮观察的状态序号为 0、8、9、11。20 段超过 1 秒的等待来自 20 个不同的生成任务和 20 个不同的源持有者，都收到过取消标记。没有干预取消判断。
- 0RM 跨停发的 12 段为 15.946 至 21.251 秒，1RM 的一段为 20.240 秒。这 13 段对应 x 为 90 至 92 的区块。第二台八地服中仅 1 个失败持有者就支撑了五千多万次失败。所需的工作量不能由失败持有者的数量单独预测。
- 例子是 0RM 任务 98435 的第四次等待。源对象 95638，位置 (90,2)，第 535 刻等 FULL，第 537 刻标记取消，第 961 刻恢复。整个间隔 21.2512533 秒。两台服这 13 段的依赖未完成时间占比下界均高于 99.996%。[实物核对](stock.csv)通过。[完整间隔](timing.csv)、[队列](period.csv)与[压测窗口](capacity.csv)按探针服独立报告。

## 时间界和反证

以返回观察行的相对时点为起点，下一次进入同一生成任务为终点。状态读取早于写行时取时，故每次见到未完成，采用同一观察锁下的**上一条记录**时间作保守下界。首次观察已完成或进入原有续调取上界。这两个界只针对该返回对象，不能代表整层的所有子任务。完成到续调入口不一定为零。提交入口到重新运行也含构造、优先级维护和派发等开销。仅为本组常规 JDK Future 的单次完成轨迹，未覆盖可强改结果或覆盖方法的对象。

每个上游任务可能自己早已就绪却未获得执行权。探针保留引用并在追踪期间增加同步与采样，不用这三台与 236 做速度排名。下一项直接标记 dwb.full 所交给排序器的原版任务。若提交到包装、包装到运行都短，继续找转换工作或未被此钩子覆盖的等待。所有摄取和 ASM 改动只存在于隔离实验服。

~~~powershell
python -S -X utf8 tools/test_layer241_report.py
python -S -X utf8 tools/layer241_report.py experiments/241 --output .local/review241
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/layer241_runs.py .local/results-new241/runs .local/new241 $mc $jar $version --reference .local/loop214a/seed --port 25741
python -S -X utf8 tools/layer241_report.py .local/results-new241 --output .local/results-new241
~~~

# 252 · 等待通知不等于按时返回

[预案](Plan.md) · [等待器](Wake.java) · [采集](../../tools/wake252_runs.py) · [复算](../../tools/wake252_report.py) · [已完成部分的原始清单](runs/manifest.json) · [拒收原始日志节选](rejected.txt)

**两台计时对照都中止，2 ms 余量路径不再使用。** 正常唤醒一台跑完，实际等待最长 24.8411 ms。即使没有主动循环读钟，等待请求中的 50 μs 也不保证 Java 代码能在 50 μs 内继续运行。缺少完成的同轮对照，不计算配对加速。

## 到底等了什么

恢复原版邮箱、队列和优先级，沿用 [246](../246/README.md) 的普通截止、临时截止和同通道一次回执。主线程仅在原条件成立时新建一次性 [JDK 21 CountDownLatch](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html)，发布等待者后重新读完成位，扣去登记时间再做至多一次限时 await。排序器正常返回先写完成位，再读取等待者并发信。两者均为 volatile，返回早于登记则第二次读能见到，反之已登记的等待者可被唤醒。每次使用独立对象，晚到的信号不能唤醒下一批。中断还原状态并拒收。没有在业务代码自旋，JDK 内部的短时重试没有另计。沿用 249 的 spin_ns 列名记录等待墙钟。计时对照仍有相同的两次读和限时请求，只省去 countDown。

[等待原因](wake.csv) · [工作号与预算](handoffs.csv) · [投递与服务](segments.csv)。0ARM 双人八地正式 768 刻，21,031 次等待被信号释放，231 次到期返回，11 次二读已完成，2 次登记时耗尽请求。共 593.04 ms，均计入整服。收到信号的 20,757 个非空续批里，紧接的检查直接执行 2,647 个，20,737 个当刻开始，20 个跨刻。单靠信号仍不能保证当刻执行。

[进度](progress.csv) · [整服](timing.csv) · [压力](pressure.csv) · [容量](capacity.csv) · [卸载](budget.csv)。主通道正式段加入 32,413 项，含 12,001 个 FULL，最后回执在 767，最久等选择 6 刻。正式段每刻均值 34.34 ms，P50 / P95 / P99 为 24.71 / 86.23 / 131.52 ms，208 刻超 50 ms，24 个 32 刻窗口中 5 个越界，未连续四窗。末档均值 14.06 ms。主线程每刻 29.68 ms CPU、31.53 MB 分配，服务器出站 47.91 MB。166,697 项卸载具备资格，32,686 次接受保存，11,716 次世界卸载。物品核对 40,960，原版选择、身份、回执、卸载额度和副作用均按自身到达史回放通过。

## 两个长停顿能否归因

[时钟锚点](anchors.csv) · [等待与暂停](pauses.csv) · [原始 GC](runs/0ARM-gc.txt)。Life 的相对时钟与 JVM 启动时钟没有共同的零点记录。先观察到两处相似时长，再排除所有 4 ms 以上等待及其前后各 200 ms 的任务时间间隙。取其他任务事件间隙与 GC 暂停，均至少 4 ms，间隙比暂停长 0～1 ms。以右端差估算偏移，仅保留启动后到首次任务相对时间范围内的候选。在候选两侧各 250 μs 内找支持的不同 GC 序号最多的组，取上中位数。4 处支持 234.9331 ms 的估计，离峰超过 1 ms 的另一组至多 2 处。用这个偏移估计另外两次暂停。

| 刻 | 实际等待 ms | 对齐的 GC | 暂停 ms | 估计重叠 ms | 进入原检查前剩余 ms | 续批 |
|---|---:|---:|---:|---:|---:|---|
|156|19.654|16|19.343|19.037|25.229|1842 → 1827 跨刻|
|441|24.841|53|24.694|24.345|16.399|14851 → 14852 同刻|

第 441 刻，工作线程在等待开始 24.8231 ms 才进入排序。主线程超时返回时工作尚未全部投递。两处暂停末端与等待末端的估计残差约 0.31 和 0.35 ms。支持 GC 参与的解释，锚点有限，记录包含采样与恢复延迟，不能排除同时发生的其他暂停，不能用于推断两台失败服。

## 为什么没有计时对照结果

同一冻结构建的 1ARM 在第 238 刻退出，重置快照复跑在第 146 刻退出。两次都是 Handoff.boundary 检到 disabled，日志显示保存结束。原保护位合并了重入、绑定与实际耗时跨越临时期限，缺失逐刻尾部，无法确认具体原因。保留脱敏日志和原始 state.json 的逐字副本 runs/manifest.json，计划两臂，clients 和文件指纹只含成功完成的一臂。复算先验证完整计划和原始文件，再仅对完成的服验客户端和事件。没有补齐或插值对照。后续分开诊断保护原因，两侧门槛一起提高到 30 ms 并关闭内部追踪，仍保留原临时截止。

## 复现

沿用 249 的双客户端与独立服环境。完整重跑可能触发保护，未完成时保留日志并用下方检查点方法核对已完成部分。若两臂均完成则复算器另做位置、生产与事件差分。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/wake252_runs.py .local/results-new252/runs .local/new252 $mc $jar $version --reference .local/loop214a/seed --port 25752
# 仅当第一服完成且第二服被拒收时，复制未经修改的检查点
if (!(Test-Path .local/results-new252/runs/manifest.json)) {
    Copy-Item .local/new252/state.json .local/results-new252/runs/manifest.json
}
python -S -X utf8 tools/wake252_report.py .local/results-new252 --output .local/results-new252
python -S -X utf8 tools/wake252_report.py experiments/252 --output .local/check252
```

# 295 · 交给玩家前还有多少空档

[计划](Plan.md) · [实现](Dispatch.java) · [输入版本](runs/manifest.json) · [逐站](path.csv) · [机会](opportunities.csv) · [逐批](pass.csv) · [两名玩家](queue.csv) · [碰撞](foot.csv)

复用 [290](../290/README.md) 的 11 个模组、双人八地、普通扫描、实际位置和前两圈建设。原时间门 0BM 与提前退出 1BM 各一台，只作诊断。20 TPS，520 刻预热、768 个完整间隔、768 刻恢复。两人均用隐藏测试客户端，见[保护回执](guard.csv)。第二人移动由控制台驱动，接收地形后走原版客户端用物。原碰撞，无支撑注入。

复用 [281](../281/Door.java) 的邻居与发送资格探针，延伸到恢复阶段。对 arq 的真实待发集合，记录 add/remove 的返回值、进出发送器的额度、批数、反馈。逐项重建集合，按 float 舍入复算补充、消耗和反馈归一。主线程在更新追踪视图和通知可发送的回调结束时检查新入队的中心是否仍在玩家实际脚下、受追踪且待发。没有重复查询生成或加载，没有插队。只测这些边界，不假设它们是所有实现能达到的理论最早时刻。九个 FULL 入口只在同一次驻留中齐全才列出最后一个。已存在的邻居不倒推其发布时间。ack 为本窗首次确认，实际用物所需的编号与确认见 [action](action.csv)。

|217 次远站访问|原时间门|提前退出|
|---|---:|---:|
|完成追踪更新|217|217|
|中心入队并发出|114|141|
|上次常规机会未发批次且有足额余额|79|54|
|有余额但已发过批次|31|85|
|额度不足 / 批次上限阻塞|4 / 0|2 / 0|
|空闲机会到实际发送合计 ms|3,096.18|1,666.84|
|两刻档空闲机会 / 56|38|22|
|一刻档空闲机会 / 112|7|2|
|首圈出现重力下落 / 7|7|7|
|两圈建成 / 14|9|12|

两服每次实际发送都在已追踪、已入队且原发送器选出该中心之后。停留内没有收到中心的情况主要发生在入队前。上表的等待是玩家时间，包含主动等待和其他工作，不能当作可直接扣除的 CPU 开销。第一个空闲发送机会至多接续一次，不能再增加额度。即使能够提前发出，也可能改变确认与移动的相对顺序。

[整服](pressure.csv)均值/P50/P95/P99 分别为 40.05/48.34/58.98/76.80 和 35.45/33.34/75.40/160.22 ms，超 50 ms 为 278 和 211 刻。移动方正式段实际发出 2,701 与 3,568 列，撤回 379 与 1,222 列，最久入队至选出 149.48 与 300.65 ms。留守方没有待发地形，需补真实的响应测量。每服检查 98,304 次、出货 40,960 件。全部 255 份地形应用与两次改建相符。停发恢复后两人队列、未确认批数都清零。第一圈以客户端承受重力且读取真实脚下方块、Y 保持 −60 作为一次站稳证据。1BM 第三站没有采到，不能按用物成功补入。

首次登录时探针在退出点引用已经失效的玩家参数，触发 VerifyError，未进入采样。修正为只在入口读取玩家参数，换新副本完整重跑。下一轮在隔离服试验，常规客户端和服务端维持原状。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/dispatch295_runs.py .local/results-new295/runs .local/new295 $mc $jar $version --reference .local/loop214a/seed --port 25295
python -S -X utf8 tools/dispatch295_report.py .local/results-new295 --output .local/results-new295
python -S -X utf8 tools/dispatch295_report.py experiments/295 --output .local/check295
```

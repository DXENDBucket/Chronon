# 258 · 同一段空白可能在队列里，也可能在任务里面

[预案](Plan.md) · [每站的分解](cause.csv) · [每次真实等待](turns.csv) · [玩家侧对齐](visit.csv) · [原始版本](runs/manifest.json)

沿用 [256](../256/README.md) 的 B，一台两客户端，不加预测票。拦截 1.21.1 原版 ChunkGenerationTask 选择并返回的 Future。只有原任务确实把它放入 pending 时才登记身份和所需坐标。复用原有 thenRun 回调入口，没有额外监听器、get、优先级调整或限速。只在第 125～240 刻收集远端中心任务。新增身份表、时间戳和共享记录锁会扰动调度，不能与另一轮相减报提速。

## 哪一步挡住了玩家

对每个中心只取和该次 get 重叠最多的 FULL 任务。本次七站都只有一个，覆盖全部 2,141.445 ms。按任务自身的事件切开，同一纳秒只记一次。

|区间|与 get 相交的合计 ms|边界|
|---|---:|---|
|enqueue|578.008|调用原提交方法至任务方法进入，含排序、排队与派发|
|run|1151.701|任务入口至返回，含内层工作、暂停和可能的阻塞|
|dependency|411.675|任务返回一个原依赖至原续选回调，含挂接与唤醒|
|resume|0.062|回调进入至再次调用提交|

玩家挂起 2073.72 ms，G1 Pause 与 get 重叠约 62.71 ms。这两项和上表重叠。不能把整段墙钟归入纯计算、GC 或 Future 内部等待。

- 最长一站 (192,0)，第 209 刻发出传送，第 210 刻 get 895.79 ms。任务 11 选中 (193,1) 的 EMPTY 依赖，至回调的 363.67 ms 内有 357.92 ms 落在 get。一次重新提交到实际执行间隔另长达 523.46 ms。中心第一个生物群系步骤请求来自 (190,−1) 的任务。给中心本身提速未必能推进最早生产者。
- (224,0) 的 459.32 ms 中，单次 run 就覆盖 446.25 ms。它自己发出步骤 3 的请求。五个中心的最长一段都落在方法内部。只改排队会漏掉这五站，需要测线程实际取到多少 CPU 以及内部调用栈。
- caller 为 0 表示首个发起者未在中心任务表登记，用 cx、cz 保留实际位置。原 Future 完成和回调入口之间仍有不可分辨的延迟。不能把邻列 EMPTY 直接解释为磁盘慢。

完整主循环 768 刻，均值 / P50 / P95 / P99 / 最大为 38.56 / 45.27 / 66.18 / 169.85 / 910.88 ms，230 刻超过 50 ms。每刻主线程 CPU 30.84 ms、分配 44.96 MB。七站四站在离开前既有明确客户端写入，又有实际中心模拟。40,960 件交付，实卸载 5,667 次。恢复段 768 刻另分配 21.05 GB。撤掉本轮 agent 即回退。

## 复现

沿用 214 的隔离快照，环境见 255。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/barrier258_runs.py .local/results-new258/runs .local/new258 $mc $jar $version --reference .local/loop214a/seed --port 25258
python -S -X utf8 tools/barrier258_report.py .local/results-new258 --output .local/results-new258
python -S -X utf8 tools/barrier258_report.py experiments/258 --output .local/check258
```

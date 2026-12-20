# 281 · 把生成、发送资格和真实发送分开

[计划](Plan.md) · [新探针](Door.java) · [输入摘要](runs/manifest.json) · [按站](contact.csv) · [生成批次](blocking.csv) · [生产者](delays.csv) · [发送条件](door.csv)

## 两台诊断服

复用 [277](../277/README.md) 主循环及场景，Minecraft Java 1.21.1 原池、普通扫描、无地面提示。保留原排序、七次真实客户端用物、双人八地和独立工厂。沿用 [269](../269/README.md) 绑定生成任务、队列、回复和旧地形位图的办法。额外记录中心及八邻居 FULL 发布入口，准备可模拟、后处理、原来的发送同步判断、取得发送资格、标记及玩家发送器的真实机会。没有新增 getChunk、Future 回调或预取。时刻只关联第一圈。

|服|完整均值 / P50 / P95 / P99 / 最大 ms|超 50 ms 刻数|CPU ms/刻|分配 MB/刻|停发后 GB|七站 get 总 ms|建成 / 先前已确认又被挡 / 早于模拟建成|末档卸载|
|---|---|---:|---:|---:|---:|---:|---|---:|
|0BM|40.99 / 48.02 / 58.48 / 93.39 / 881.93|264|34.95|48.86|10.38|3036.53|6 / 1 / 5|0|
|2BM|57.35 / 47.97 / 65.28 / 137.88 / 12108.04|273|35.60|43.42|8.44|14079.19|3 / 4 / 2|0|

正常 20 TPS，520 刻预热、768 个完整间隔、停发后 768 刻在线。CPU、分配均指主线程。两服有同一组额外观测。第二服首访期间在同一机器复核第一服的原始记录，复核命令耗时约 9 秒，与第三站的异常存在时钟重叠。第一服也有少量旧表读取。两服只定位，不作为彼此的性能对照。未同步记录进程调度、硬缺页或其他应用的 CPU，不能宣称复核、硬件或磁盘造成该尖峰。

## 第 162 刻与第 277 轮的关系

|服|同步取列总 ms|目标任务等待位图 ms|前批等待且目标已排队 ms|未由两者解释 ms|
|---|---:|---:|---:|---:|
|0BM|3,036.53|2,920.14|33.53|82.86|
|2BM|14,079.19|12,896.96|0|1,182.23|

2BM 的 X 96，整服第 162 刻 12,108.04 ms，同步取列 12,040.54 ms。生成任务等待位图 11,035.59 ms，且 2 发布到 3 启动的重叠段 11,036.42 ms。单看区域 (3,−1) 占用这条依赖的 10,934.97 ms，访问了全部 1,024 格。发起读取至进入存储处理累计 10,880.52 ms，处理合计 2.95 ms，退出到调用方返回 45.06 ms。没有区块本体数据要读。该区域原始 [slots](runs/2BM-slots.csv.gz) 请求等待中位 0.028 ms，最大 371.02 ms。不是一次十秒读盘。主线程 park 11,387.87 ms，GC 暂停重合约 113.00 ms，可能与上述时间重叠，不再相加。仍有约 1,005 ms 取列时间未由任务自身和前驱的位图等待解释。

第一服同站也有 853.12 ms 同步取列，844.35 ms 由目标任务等待位图覆盖。另有 X 32 确认是前批等待。能定位的是这两台服的实际阻塞者。277 的四秒样本只有相同阶段和入口，缺少生产者身份，无法事后认定成因相同。

## FULL 至真正发送

本地原版字节码显示 ChunkMap.prepareTickingChunk 请求半径 1 的邻域。14 站在后处理之前均收齐九个 FULL 发布入口。以中心时间为起点，共 1,063.37 ms 至实际发送入口。其中 826.13 ms 到最后一个邻居发布入口，64.48 ms 至后处理开始，0.49 ms 后处理至原同步检查，之后标记待发送约 0.29 ms，169.35 ms 等下次本玩家发送机会，2.62 ms 到实际发送。邻域计时是发布入口之间的时间差，不等于纯生成 CPU。

14 次发送同步检查均已满足，14 次都在标记后的第一次发送机会选到该中心。没有发现受到未确认批次上限阻挡的中心。这个结果不够支持放宽流控或提前暴露未完成后处理的区块。

[Moonrise mc/1.21.1](https://github.com/Tuinity/Moonrise/blob/mc/1.21.1/src/main/java/ca/spottedleaf/moonrise/patches/chunk_system/scheduling/ChunkTaskScheduler.java#L370-L392) 会调高邻居优先级，[C2ME ver/1.21.1](https://github.com/RelativityMC/C2ME-fabric/blob/ver/1.21.1/c2me-rewrites-chunk-system/src/main/java/com/ishland/c2me/rewrites/chunksystem/common/TheChunkSystem.java#L55-L84) 依据状态与依赖构造加载上下文。这里只借鉴按实际生产者定位的办法。最大的等待在已经运行的任务内，先改变它向存储线程送出请求的方式，不假设提高中心任务优先级就能绕开依赖。无代码复用。

## 复核

按 [275](../275/README.md) 准备资源。不要并行复核或制造桌面负载来追求单次最大值。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/door281_runs.py .local/results-new281/runs .local/new281 $mc $jar $version --reference .local/loop214a/seed --port 25281
python -S -X utf8 tools/door281_report.py .local/results-new281 --output .local/results-new281
python -S -X utf8 tools/door281_report.py experiments/281 --output .local/check281
```

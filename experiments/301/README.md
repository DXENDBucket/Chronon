# 301 · 等了很久的那一格，何时才有执行器机会

[方案](Plan.md) · [执行器](Handoff.java) · [版本与输入](runs/manifest.json) · [前置任务](blocking.csv) · [时间拆分](handoff.csv) · [整服](groups.csv) · [恢复](end.csv)

**优先追本次投递之前的同一邮箱。** 两台 1.21.1 普通扫描、原时间门双人服均关闭发布接续，采用 [297](../297/README.md) 原始生存输入、预热、768 刻正式窗口与等长在线恢复。两台独立诊断服都带探针，编号 0 和 2 都是原逻辑。保留两名玩家、七站两次用物和 40,960 件出库。没有做两种算法比较。

复用 [269](../269/README.md) 的原任务令牌、生成批次与区域读取链，用 [261](../261/README.md) 的原访问者身份对齐 1,024 格及返回。仅在测量范围内给原 I/O 邮箱的 Executor 加一层，记录给定执行权时刻与真正开始的线程和时刻。每格按实际执行它的那一次投递计时。若执行器先拿到任务，负间距截为零，不把空档倒算给请求。请求线程周期开销包括在测量内，不把周期等同于调度等待。

|首圈 7 站合计 ms|0BM|2BM|
|---|---:|---:|
|同步取得中心|2,698.24|2,450.95|
|目标任务自己等待位图|2,459.90|2,282.16|
|已入队却被前批的位图阻挡|69.21|24.32|
|未由这两种解释|169.13|144.47|
|两种等待内，从逐格请求到对应执行器投递|2,127.23|1,855.09|
|投递到开始运行|137.71|185.10|
|开始到进入实际处理|16.78|17.42|
|实际存储处理|14.00|16.47|
|处理退出到原消费者记录返回|172.98|175.64|

以上五段只在交集上计。构建启动、逐格间隙和发布等另见 [delays](delays.csv)。在交集内的 14,253 和 13,242 个访问里，仅 157 和 6 个由访问者所在构建线程在发起后取得对应执行器投递。单改这个入口只能直接覆盖约 1.97 ms 调度等待。仅靠这次观察，无法把投递前的时间判作操作系统、文件系统或线程池排队。首台区域 (5,0) 有一格等了近 476 ms，必须找出正在执行的前驱。

|完整间隔，每服 768 个|0BM|2BM|
|---|---:|---:|
|均值 / P50 ms|40.50 / 45.92|41.19 / 48.71|
|P95 / P99 / 最大 ms|63.28 / 112.09 / 1,689.46|57.80 / 101.75 / 761.08|
|超 50 ms|217|277|
|主线程 CPU 秒 / 分配 GB|25.70 / 25.68|27.09 / 29.70|
|首圈 / 次圈建成|4 / 6|6 / 4|
|余砖 / 已应用远站|4 / 111|4 / 123|
|恢复分配 GB / 最后卸载刻|20.65 / 1,030|6.65 / 860|

保留实际预算、地形版本、双方回声、队尾和停发恢复表。未触发连续四个预算窗口超时，未测得最大容量。额外记录对象、时钟、线程本地访问与周期开销可能扰动执行器，不用两台的差异估计性能收益。撤掉试验代理即恢复原版。这里也不能为 297 的历史长尾补造身份。

## 复现

按 297 准备隔离世界与鼠标保护。先单独采集 0BM，执行 partial 校验，之后执行 2BM。复核已存档数据用末行。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
foreach($id in '0BM','2BM') {
python -S -X utf8 -u tools/turn301_runs.py .local/results-new301/runs .local/new301 $mc $jar $version --reference .local/loop214a/seed --port 25301 --jobs $id
if($LASTEXITCODE){throw $id}
python -S -X utf8 -c "import sys;sys.path.insert(0,'tools');from turn301_report import partial;from pathlib import Path;partial(Path('.local/results-new301/runs'),'$id')"
if($LASTEXITCODE){throw $id}
}
python -S -X utf8 tools/turn301_report.py .local/results-new301 --output .local/results-new301
python -S -X utf8 tools/turn301_report.py experiments/301 --output .local/check301
```

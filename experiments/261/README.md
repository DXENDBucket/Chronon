# 261 · 空区域的 14,336 次往返没有读到一条区块内容

[事先问题](Plan.md) · [逐区域分解](regions.csv) · [与玩家请求相交](critical.csv) · [未就绪时取到的 Future](waiters.csv) · [逐列](runs/0BM-slots.csv.gz) · [版本与配置](runs/manifest.json)

在 [258](../258/README.md) 的 1.21.1 双客户端 20 TPS 独立服上，按实际 4,432 次 isOldChunkAround 查询复算。每次用原调用的坐标和半径裁剪位图，核对区域枚举顺序、首次命中、返回值、位图位序及覆盖的 1,024 个位置。仅观察，不另加 Future 回调。保留启动期的四个本地区域，和正式传送触发的十四个远端区域分开。

|范围|取位图次数|构建数|取到未完成|逐列邮箱请求|通道内容读取|有待写标签 / 删除|
|---|---:|---:|---:|---:|---:|---:|
|本地区域|2,625|4|4|4,096|870|0 / 0|
|七处远端|10,821|14|14|14,336|0|0 / 0|

每次取 Future 时先观察 isDone，取到未完成不代表一定停放线程。本次每个位图仅一次观察到未完成，后续 13,428 次均已就绪。不能据此断言没有可能共享等待。缓存索引按同一 worker、区域二元组识别，发生重复构建即超出本探针范围。计算线程和实际执行邮箱内读取的线程每次都不同。未计 CPU 上下文切换，未把 Java FileChannel 的返回字节当作物理盘流量。通道计数仅限区块记录本体，打开文件、区域文件头和系统缓存另计。

## 真正的时间差

远端 14 份位图构建墙钟之和 2194.03 ms。其中发出至邮箱方法入口 2002.49 ms，方法内部 11.78 ms，方法退出至原调用者完成该列 139.91 ms，其余 39.86 ms。每列包括请求准备、邮箱调度、宿主扫描及结果交接，后两段含回调开销。总和不能当作直接可消除的整服时间。870 次本地 NBT 遍历含按需解压，远端连遍历入口都没有。

最慢的第 194 刻玩家同步请求在 (160,0)，get 为 662.69 ms。任务 10 的位图 join 与之重叠 649.23 ms。最长单次重叠 369.92 ms，查询坐标却是 (157,−3)，等待区域 (5,−1)。该区 1,024 列查询中有 80 次发出至执行超过 1 ms，最长约 7.07 ms。七站 get 合计 2215.71 ms，同任务 join 相交 1744.81 ms。末站 (224,0) 仍有一次约 343 ms 的重新派发，get 362 ms 中同任务 join 只有约 28 μs。仅改位图无法保证消除所有慢刻。第 260 轮采样由此得到进一步定位。

## 代价与决定

单次诊断，完整间隔 768 刻的均值 / P50 / P95 / P99 / 最大值为 39.50 / 48.08 / 58.50 / 81.45 / 717.50 ms，253 刻超过 50 ms。主线程 CPU 35.34 ms、分配 56.19 MB/刻。含 248 次传送、40,960 件交付，停发后另留 768 刻，主线程又分配 14.89 GB。七站都收到中心列，四站离开前进模拟。关联表、对象和计时会扰动调度，禁止拿这台作候选的净收益基线。

优先在本来就要访问区域文件的第一个邮箱回合查清头部和待写队列，保留原首次打开、错误及普通查询。空区域的逐列任务比解压更值得先查。关掉本轮实验 agent 即回退。

## 复现

沿用 214 的隔离快照及 255 的资源。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/bitmap261_runs.py .local/results-new261/runs .local/new261 $mc $jar $version --reference .local/loop214a/seed --port 25261
python -S -X utf8 tools/bitmap261_report.py .local/results-new261 --output .local/results-new261
python -S -X utf8 tools/bitmap261_report.py experiments/261 --output .local/check261
```

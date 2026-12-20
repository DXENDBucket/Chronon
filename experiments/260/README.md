# 260 · 新地形生成任务在等旧地形索引

[预案](Plan.md) · [线程时间](inside.csv) · [实际栈](samples.csv) · [原任务](turns.csv) · [玩家侧](cause.csv) · [原始版本](runs/manifest.json)

**下一步优先研究旧地形判定如何生产。** 玩家在等目的列的 FULL，负责生成的工作线程本身可能还在同步等待另一个结果。仅看任务已开始或中心步骤用时很短会漏掉这一层。尚未证明跳过旧地形判定安全，尤其不能破坏混合版本世界的地形边界。

## 直接证据

复用 [258](../258/README.md) 的原版区块调度与 256 B 输入。另在中心 FULL 任务每次 runUntilWait 进出时从当前线程取 CPU 时间。独立守护线程约每 4 ms 检查一次，只读取仍处于同一调用且已经持续 4 ms 以上的线程。用任务序号、单调时间和进入/退出边界归属样本。实际 49 段，211 个样本。下列是全部超过 100 ms 的段，五段均完全落在玩家同步 get 区间内。

|中心列 X|get ms|单段墙钟 ms|该段线程 CPU 增量 ms|旧地形 join 样本 / 本段全部|
|---:|---:|---:|---:|---:|
|96|284.99|269.32|15.625|44 / 44|
|128|173.73|159.18|0|31 / 31|
|160|331.88|314.52|0|62 / 62|
|192|181.77|167.37|0|32 / 32|
|224|209.82|193.45|0|39 / 39|

这五段合计 1103.83 ms。208 个样本全是 WAITING，方向从调用者至等待点为 ChunkGenerationTask.runUntilWait → ChunkStatusTasks.generateBiomes → Blender.of → WorldGenRegion.isOldChunkAround → ChunkStorage.isOldChunkAround → IOWorker.isOldChunkAround → CompletableFuture.join → park。未见可报告的 Java 锁持有者。其余三个样本来自短段，均 RUNNABLE。

这也修正了 [256 的定位](../256/gaps.csv)。当时首访 get 的 90.2% 落在**目标中心**步骤 2 发布后和步骤 3 请求前。这不排除同一个任务正替其他坐标生成生物群系。本次 (160,0) 中心步骤 3 的同步方法只占 1.8 μs，所在任务一次运行却达 314.52 ms。方法栈证明这次经过旧地形检查，没有采集内部邻列参数，不能指定是哪一列、哪个区域最慢。另两站的最长段在入队到执行之间。

## 核对宿主

在本机获准使用的 Java 1.21.1 专用服上检查方法描述符和调用点。所用同版客户端映射 SHA-256 为 `140c47931cccc8fc9e4c22d7603e2d714d1a953a146f51ea7397d95c955536ec`。以下命令只读本地现有资源。

```powershell
$map = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts/minecraft_1.21.1_client_mappings.txt"
Select-String -Path $map -Pattern 'isOldChunkAround|generateBiomes\(|Blender of\(|runUntilWait'
javap -p -s -c -classpath ".local/loop214a/seed/lib/*" dwb eaa dwl
```

dwb.e 在生成中调用 eaa.a。dwl.a(dcd,int) 对涉及区域的 BitSet Future 调用 join。缺失时有异步构建路径，dwl.c(int,int) 枚举区域内位置，内部扫描关注 DataVersion 和 blending_data，单列扫描也有 join。对读到的复合标签，缺数字版本、版本低于 3441 或有复合 blending_data 时判旧。无记录、读取异常、正在写的 NBT、缓存替换和同时到达的请求须另外核对。最外层等待已确认，未直接测内部实际扫描次数，不能断言花在磁盘、解压或逐列交接的比例。

## 代价与范围

七次首访 get 共 1327.17 ms，玩家挂起 1222.36 ms，估计与 G1 Pause 交集 14.74 ms。与 get 重叠的任务执行段 1156.53 ms，入队到选中 96.45 ms，返回依赖至回调 74.06 ms，回调到提交 0.138 ms。采样线程也会造成开销，单次从取样开始到记录最长 10.71 ms，Windows 线程 CPU 计时有明显量化，零增量不表示没有工作。样本比例不能换算成精确等待时间，不能把这五段直接从主循环中扣除。

一台实际双客户端 20 TPS 服。768 刻完整间隔均值 / P50 / P95 / P99 / 最大为 38.65 / 46.90 / 59.65 / 106.17 / 385.63 ms，240 刻超过 50 ms。每刻主线程 CPU 34.93 ms、分配 49.62 MB。交付 40,960 件，正式段实卸载 7,583 次，另 768 刻在线恢复分配 10.78 GB。仅用于定位，无加速结论。移除测试 agent 即回退，未更改宿主算法。

## 复现

同 255 的本机环境及 214 快照。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/inside260_runs.py .local/results-new260/runs .local/new260 $mc $jar $version --reference .local/loop214a/seed --port 25260
python -S -X utf8 tools/inside260_report.py .local/results-new260 --output .local/results-new260
python -S -X utf8 tools/inside260_report.py experiments/260 --output .local/check260
```

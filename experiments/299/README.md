# 299 · 第一份完整地形迟到，后来的改建能否保住

[预案](Plan.md) · [服务端改建](Edit.java) · [客户端读回](Observe.java.in) · [逐站版本](edits.csv) · [实际用物](action.csv) · [清单](runs/manifest.json)

**14 个首圈标记点全部先应用旧玻璃，再通过方块更新读到金块。349 次后续完整替换和最终 14 处区域记录都是金块。** 保留原版快照、增量更新和发送顺序。只看最终磁盘会错过短暂可见的旧状态，直接把新状态视为客户端已经知道也会出错。

## 构造时序

复用 [297](../297/README.md) 高卸载首对，控制台传送、两名隔离生存客户端、8 地和 14 次普通建设不变。首圈每站额外写两次独立标记。服务端确认该玩家已追踪且实际待发后，经原版命令在区块内 (13, −60, 3) 写玻璃。核对原集合实际取出中心并发送。在本批发送器返回处改成金块。第二人每站第一次替换完整地形前等至少 100 ms。

对同一客户端区块，在原地形应用后读取标记，收到方块更新时在原处理器返回后复读，直到首次看到金块。后续每次完整替换都重新核对。方块处理器编号 2 表示单块更新，3 表示多块更新。读取已有对象，未额外请求区块。核对最终区域记录时解码对应分区调色板与格子。原有两次放砖、位置确认、实际扣减、主线程和工厂出货另按 297 核验。

|七站首圈及后续|普通|发布后接续|
|---|---:|---:|
|首批走接续|0|7|
|改金块后才应用玻璃|7|7|
|比改建晚应用的范围 ms|103.58～136.46|104.48～137.70|
|玻璃读回至首次读到金块 ms|1.00～25.93|1.00～32.87|
|后续完整替换均为金块|148|201|
|最终建成 / 背包|11 / 3|13 / 1|
|实际出库件数|40,960|40,960|

单端记录中所有首次纠正都发生在单块更新后。跨进程对齐依赖[时钟](clock.csv)，两台校准范围分别为 2.20 和 1.89 ms，14 次迟到都超过 5 ms 余量。这里测的是客户端处理后的状态，不推断是哪一帧显示给用户。只验证原连接上的有序迟到、重访和停服存档，未覆盖任意网络乱序、断线重发或陌生回调。此对有刻意等待和额外命令，仅作正确性挑战，不并入性能样本。若复现漏写、倒退或错误扣减，先撤下接续，沿用原发送器。

## 复现

使用 297 同一输入快照及本机依赖。最后一行可单独复核归档。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
foreach($id in '0BM','1BM') {
python -S -X utf8 -u tools/edits299_runs.py .local/results-new299/runs .local/new299 $mc $jar $version --reference .local/loop214a/seed --port 25299 --jobs $id
if($LASTEXITCODE){throw $id}
python -S -X utf8 -c "import sys;sys.path.insert(0,'tools');from edits299_report import partial;from pathlib import Path;partial(Path('.local/results-new299/runs'),'$id')"
if($LASTEXITCODE){throw $id}
}
python -S -X utf8 tools/edits299_report.py .local/results-new299 --output .local/results-new299
python -S -X utf8 tools/edits299_report.py experiments/299 --output .local/check299
```

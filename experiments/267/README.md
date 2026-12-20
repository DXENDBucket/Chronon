# 267 · 构造时相同的地形，保存时已有 245 个方块不同

[预案](Plan.md) · [构造器探针](Edge.java) · [首次状态](edge.csv) · [关服后](terrain.csv) · [差异类型](blocks.csv) · [环境与原始记录](runs/manifest.json)

重做 [264](../264/README.md) 三份普通世界，从本轮同一快照起步。旧记录位置仍是 (511,1)。plain 和 mixed 只差 blending_data，shadow 在 mixed 上另开空判断旁路，所有区域都保留原扫描。对正在由 ProtoChunk 构造的八个相邻 LevelChunk，在构造器正常返回前读本列已有的 24 个区段。只查区段内数据，无新增区块访问。保留每个位置的原版注册表状态号，以及每个 4³ 单元的群系资源名。状态号只在此固定版本和相同注册表下比较。读取、反射和压缩都有开销，不用作计时。

|对 mixed|首次构造的 786,432 个方块|首次构造的 12,288 个群系单元|保存后九列不同方块数|
|---|---:|---:|---:|
|plain|280,640|12,288|286,114|
|shadow|0|0|245|

**先证实对照能感知标记，再判断旁路一致性。** 跨区域三列也全部发生变化。两份带标记的逐位复算、168 个不同查询及八个新邻居的方块、群系全部相符。关服时差异仍然存在，冷重开 shadow 后相对首次 mixed 快照有 819 处不同。比较范围从八个新邻居扩到九列，包含原平地。两个进程不在同一世界刻停下，不能把这些差额全部解释成相同输入上的流体顺序变化。该检查能定位首次读出时相同的部分，不能担保之后的光照、更新、掉电或完整存档相同。

混合世界仍用原扫描。任何接管方案都要保留实际消费时的正确结果和可见顺序。撤下探针即可回退。

## 复现

```powershell
python -S -X utf8 -u tools/edge267_runs.py .local/results-new267/runs .local/new267 .local/loop214a/seed --port 25267
python -S -X utf8 tools/edge267_report.py .local/results-new267 --output .local/results-new267
python -S -X utf8 tools/edge267_report.py experiments/267 --output .local/check267
```

# 315 · 原刷新路径冷启动与跨界续建

[预案](Plan.md) · [运行器](../../tools/return315_runs.py) · [核验](../../tools/return315_report.py) · [原始清单](runs/manifest.json)

四份正常关服后的完整快照来自 [314](../314/README.md) 的 0、1、8、9。卸下额外接续、提前刷新与慢接收，使用原版发送路径的 Chronon 独立服，保留 11 个玩法模组和计时。每份用两个[已保护](guard.csv)的生存客户端进服。控制台把旅行者依次送回七站，核对实体方块后用客户端脚本步行跨界、返回，另给一砖在第七站 Z=6 用一次。没有人工键鼠、断电或强杀恢复测试。

[逐站](site.csv)、[恢复](restart.csv)和[库存](stock.csv)用初次磁盘内容、现场、两个人的背包和第二次磁盘内容核验。四服原有 12、13、13、13 块，背包 2、1、1、1 块，重新保存各多一块，共 55 块。每服 40,960 件实物和原生账本相符，玩家输入轨迹均两次越过 Z=16，无坐标跳跃。恢复功能通过。

|服|回访间隔数 / 最大 ms|步行间隔数|步行均值 / P50 / P95 / P99 / 最大 ms|步行超 50 ms|
|---|---:|---:|---|---:|
|P0|167 / 736.71|133|7.47 / 3.40 / 34.10 / 41.94 / 42.72|0|
|P1|125 / 135.97|130|9.40 / 3.65 / 48.65 / 54.50 / 82.69|5|
|L0|240 / 356.73|129|11.11 / 4.78 / 46.26 / 61.65 / 79.30|5|
|L1|184 / 176.07|132|49.14 / 49.97 / 73.93 / 80.39 / 124.81|66|

[时间窗](pacing.csv)仅纳入完整落在窗口内的间隔，从相邻起点扣主动限速。[时钟](anchors.csv)各窗漂移低于 2.4 ms。L1 步行异常重，其进程与本机 314 Git 归档时间重叠，无法归因，保留原始结果。没有用这四个不同世界估计提前刷新的收益。两对分别有 [1,110 和 1,649 个共同坐标](locations.csv) 的生成阶段不同。只保留区域布局摘要与关键存档，完整原世界可用 314 重跑得到新的样本。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/return315_runs.py .local/results-fresh315/runs .local/fresh315 $mc $jar $version .local/fresh314 --port 25315
python -S -X utf8 tools/return315_report.py .local/results-fresh315 --output .local/results-fresh315 --ref .local/results-fresh314 --stopped .local/fresh314/stopped
python -S -X utf8 tools/return315_report.py experiments/315 --output .local/check315
```

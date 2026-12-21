# 308 · 原版交付重新接手后，六份世界能否继续建设

[预案](Plan.md) · [输入与文件摘要](runs/manifest.json) · [冷重开](restart.csv) · [每站](site.csv) · [实际库存](stock.csv) · [完整间隔](intervals.csv) · [复核代码](../../tools/return308_report.py)

按 [307](../307/README.md) 预选普通、逐格判空、慢接收各一对。P 为 0/1，E 为 6/7，L 为 8/9。撤下发送、判空、慢接收和首次点击代理，用完整停服副本启动新进程。不清系统缓存。Minecraft Java 1.21.1、Java 21、11 个相同原生模组。每服两名真实生存客户端，均有[鼠标保护](guard.csv)。复用 [305 的时钟](../305/Footclock.java)和 [293 步行输入](../293/README.md)。控制台传送第二名玩家逐站检查，在空副手单独给一块砖。客户端按实际服务端过界与返回信号前进、折返、用物。脚本控制，服务端不代放。

|来源|原有 / 原背包 / 保存后建筑|步行格数|停服已存列 / FULL|回访均值 / P99 ms|步行均值 / P99 ms|步行超 50 ms|
|---|---:|---:|---:|---:|---:|---:|
|P0|9 / 5 / 10|25.85|8,264 / 943|42.62 / 399.61|11.72 / 141.20|7 / 135|
|P1|12 / 2 / 13|25.62|9,308 / 1,562|43.19 / 655.46|10.01 / 52.10|2 / 129|
|E0|10 / 4 / 11|25.90|10,055 / 2,014|45.74 / 342.49|15.32 / 97.31|10 / 138|
|E1|13 / 1 / 14|25.87|9,721 / 1,801|44.39 / 171.71|8.57 / 45.81|0 / 136|
|L0|12 / 2 / 13|25.74|10,054 / 2,025|46.49 / 167.15|42.51 / 67.71|57 / 132|
|L1|13 / 1 / 14|25.85|9,450 / 1,506|47.42 / 493.57|35.32 / 110.14|46 / 134|

- 42 站合计 69 块原建筑和 15 块原背包物品，原背包不变，六块新增后 75 块实存。每服步行双向过界各一次，最大采样跳变小于 0.216 格。每服另核对工厂 1,024 路、40,960 件实物和原生账本。正常保存、flush 和退出通过。没有把工厂产物当成额外测试砖，未覆盖异常断电和跨文件原子恢复。
- [区间分布](pacing.csv)含 P50、P95、最大值、每刻两次普通机会及位图构建。只纳入两端都处于回访或步行范围内的完整间隔，仅扣主动限速。原始时间为 ns，epoch 与 elapsed_ms 为 ms。[整次进程](bounds.csv)的壁钟与单调时钟偏移范围最高 41.68 ms。P1 的异常在两段之间，L1 的在回访之前。局部复算包含最后一个间隔的右端在内，[十二个窗口](anchors.csv)均在 2.39 ms 以内。
- L0 回访和步行都没有新位图构建，回访无可扣主动等待，步行仅 0.96 秒。P0、P1 步行同为零构建却各有约 5.16 秒主动等待。仍然有其他工作。这次没有采集分项归因或持续容量。
- [提取器](../../tools/footprint305.py)对照原停服目录摘要检查 108 个主世界区域文件，验证扇区、长度、坐标及版本，留存[逐列阶段摘要](columns.csv.gz)。P、E、L 各有 [2,002、1,309、2,201 个共有坐标](locations.csv)的生成阶段不同，独有列也不等。六份世界能继续使用，计时仅作现象记录。比较重访优化仍应在同一停服副本上交替运行。

## 复现

离线从归档的逐列摘要和运行记录复核，运行下方最后一行。重新读取区域文件需要在本地先按 307 复现实服，保留六份停服副本，使用另一隔离目录。采集版本和指纹见 manifest。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/return308_runs.py .local/results-new308/runs .local/new308 $mc $jar $version .local/new307 --port 25308
python -S -X utf8 tools/return308_report.py .local/results-new308 --output .local/results-new308 --ref .local/results-new307 --stopped .local/new307/stopped
python -S -X utf8 tools/return308_report.py experiments/308 --output .local/check308
```

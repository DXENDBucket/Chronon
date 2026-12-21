# 312 · 去除进度观察与回声后继续建设

[预案](Plan.md) · [版本与输入](runs/manifest.json) · [启动与实际位移](restart.csv) · [完整间隔](pacing.csv) · [检查器](../../tools/revisit312_report.py)

将 [311](../311/README.md) 的四份完整停服副本分别复制到隔离目录。每次都重启 Minecraft Java 1.21.1 独立服、Java 21 和相同的 11 个原生模组，不清操作系统缓存。去掉本阶段反馈、延迟及发送改动，保留 [305 的计时](../305/README.md)与[鼠标保护](guard.csv)。两名真实生存客户端加入，控制台传送第二名玩家回访七站并核查现场，在空副手给一块独立测试砖。客户端执行输入脚本，实际步行穿越区块边界再折返，用一次物品。没有用服务器命令代放。

|世界|原建筑 / 原背包 / 再保存建筑|步行格数|回访完整间隔均值 / P99 ms|步行均值 / P99 ms|步行超 50 ms|
|---|---:|---:|---:|---:|---:|
|P0，0BM|7 / 7 / 8|25.42|45.38 / 667.23|6.54 / 41.86|1 / 131|
|P1，1BM|12 / 2 / 13|25.62|48.88 / 124.72|8.74 / 48.54|1 / 131|
|L0，8BM|6 / 8 / 7|25.62|42.95 / 428.36|7.73 / 44.94|1 / 131|
|L1，9BM|14 / 0 / 15|25.42|44.42 / 101.95|49.98 / 83.11|71 / 130|

- 28 站和双方原背包逐项核对。原砖 39 块在世界、17 块在背包，新增四块后实存 43 块。每服两次过界，单个采样位移小于 0.216 格。每服另查 [1,024 路与 40,960 件出库](stock.csv)、原生账本和现场结果。正常保存与退出后读取玩家及世界文件。未覆盖异常崩溃和跨文件原子恢复。
- [边界](anchors.csv)只取起止均在窗口内的完整间隔，扣主动限速，其余实际等待保留。窗口内壁钟与单调时钟偏移范围至多 4.42 ms。每个间隔两人均有普通发送机会。L1 步行没有新位图扫描和可扣除的主动限速，仍有 71 个慢间隔。未监测这次慢刻的内部归因。
- [逐列摘要](columns.csv.gz)按停服快照哈希核查后提取。四份世界已保存列数 8,242 至 10,257。两对[共有坐标](locations.csv)中生成阶段不同的有 1,238 与 2,344 个。不能拿这四份世界的时间差评价交付优化。若继续查步行，要从同一完整副本交替重开。

## 复现

最后一行从归档的字段摘要开始。重新采集须先按 311 实测并保存四份停服副本。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/revisit312_runs.py .local/results-fresh312/runs .local/fresh312 $mc $jar $version .local/fresh311 --port 25312
python -S -X utf8 tools/revisit312_report.py .local/results-fresh312 --output .local/results-fresh312 --ref .local/results-fresh311 --stopped .local/fresh311/stopped
python -S -X utf8 tools/revisit312_report.py experiments/312 --output .local/check312
```

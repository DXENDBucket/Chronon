# 288 · 提前结束轮转的世界能否正常再开

[预案](Plan.md) · [来源与文件清单](runs/manifest.json) · [逐站](site.csv) · [双人重开](restart.csv) · [工厂](stock.csv) · [鼠标保护](guard.csv)

从 [287](../287/README.md) 事先选定的四个完整停服世界各取一份副本。新进程使用常规独立服，去掉轮转改动、支撑特例和详细追踪。两名隔离的真实客户端重新登录，按命令让第二名玩家到访七站，服务端逐一检查，随后正常退出和二次保存。没有重发任何放砖请求。

|来源|原试验|世界中的砖|背包中的砖|磁盘、现场、二次保存相符|
|---|---|---:|---:|---:|
|0BM|原碰撞对照|7|0|7/7|
|1BM|原碰撞实验|5|2|7/7|
|6BM|固定支撑对照|7|0|7/7|
|7BM|固定支撑实验|7|0|7/7|

1BM 的中心区块 X 64 和 192 仍为空气。合计 26 块落地，2 块留在背包。检查各世界两名玩家的 Inventory 内容及工厂出库状态，每服 1,024 条路由、40,960 件实物、原生余额零。所用的 7 块测试砖单独计数。八个客户端均有鼠标保护记录。

本轮验证正常冷启动，不涵盖强杀、停电、任意模组重入或所有未抽查区块。库存与现场吻合不能证明上一轮两条路径的事件次序等价。没有向玩家世界或安装器部署改动。

## 重跑

先按 [287 的指令](../287/README.md#重跑) 生成同名缓存及其 results- 前缀的同级记录目录，保留 stopped 下的完整世界。归档保留指纹和核验所需内容，最后一行单独复算不需要原世界或启动游戏。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/reopen288_runs.py .local/results-new288/runs .local/new288 $mc $jar $version .local/new287 --port 25288
python -S -X utf8 tools/reopen288_report.py .local/results-new288 --output .local/results-new288 --ref .local/results-new287
python -S -X utf8 tools/reopen288_report.py experiments/288 --output .local/check288
```

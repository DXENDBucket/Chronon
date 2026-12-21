# 298 · 退出分发实验后，冷重开和步行仍能继续建设

[预案](Plan.md) · [版本和停服快照](runs/manifest.json) · [恢复](restart.csv) · [逐站](site.csv) · [库存](stock.csv) · [鼠标保护](guard.csv)

在 [297](../297/README.md) 开跑前选定 0/1 与 6/7，分别代表提前退出门与原门、普通发送与接续。每份世界均从完整停服副本恢复到常规 Minecraft Java 1.21.1 专用服与原 11 个独立模组。撤掉实验代理和回声。复用 [293 客户端输入](../293/Walk.java) 和[恢复校验](../../tools/walk293_report.py)。两人同时在线，先由控制台逐站传送第二人核对旧砖和空位。仅在第七站单独给空副手一块石砖。此后由客户端脚本给移动输入，走过区块边界再返回，实际用物并正常停服。

|来源|原落地 / 余砖|二次保存落地|轨迹长度（格）|跨界次数|
|---|---:|---:|---:|---:|
|0BM|9 / 5|10|25.90|2|
|1BM|13 / 1|14|25.81|2|
|6BM|12 / 2|13|25.90|2|
|7BM|13 / 1|14|25.62|2|

原有 47 块保留，背包余 9 块未变，新增的 4 块全在目标位置。逐服核对玩家数据、区域记录、原生账本、1,024 路实物 40,960 件及待领零件数。测试砖与工厂出货分开。八个客户端均有隔离回执。本轮说明正常保存后可以脱离试验继续建设。短程走路不代表远站卸载，也未测试崩溃、模组替换或在线迁移。

## 复现

前两条 Python 命令使用 297 新采集留下的停服副本和原始记录，最后一条只复核已归档数据。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/rejoin298_runs.py .local/results-new298/runs .local/new298 $mc $jar $version .local/new297 --port 25298
python -S -X utf8 tools/rejoin298_report.py .local/results-new298 --output .local/results-new298 --ref .local/results-new297
python -S -X utf8 tools/rejoin298_report.py experiments/298 --output .local/check298
```

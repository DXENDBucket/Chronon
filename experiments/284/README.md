# 284 · 换回常规读法，双人重开四个工厂

[预选](Plan.md) · [输入世界与版本](runs/manifest.json) · [汇总](restart.csv) · [逐站](site.csv) · [鼠标保护](guard.csv)

按 [283](../283/README.md) 的预选取第一对固定支撑和原碰撞对照。每次复制一个完整正常停服的世界，启动新的 Demo 12 服和两个客户端。关闭读取窗口、地面提示和实验计时。保留隐藏测试的鼠标保护。两人以相同身份重新加入，脚本命令传送 ChrononTwo 复访并在服务端核对现场，不重新放砖。二人退出后再保存停服。

|来源|试验时的碰撞和读取|重开现场有砖|背包余砖|实物库存|原生余量|
|---|---|---:|---:|---:|---:|
|0BM|固定支撑，逐个|7|0|40,960|0|
|1BM|固定支撑，32 格|7|0|40,960|0|
|6BM|原碰撞，逐个|4|3|40,960|0|
|7BM|原碰撞，32 格|2|5|40,960|0|

28 处在第一次关服、重开现场和第二次关服一致。20 块已建、8 块留在相应玩家背包。包括 7BM 的 X 160，那里仍为空气。每份世界比较两个玩家的 Inventory、工厂实际库存和解压后的完整原生账本。未验证崩溃、并发外部写入或跨系统原子性。

## 重跑

先按 283 得到同级的 .local/new283 和 .local/results-new283。重新采集的结果应参照同次 283，最后一行用归档核对本次结果。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/reopen284_runs.py .local/results-new284/runs .local/new284 $mc $jar $version .local/new283 --port 25284
python -S -X utf8 tools/reopen284_report.py .local/results-new284 --output .local/results-new284 --ref .local/results-new283
python -S -X utf8 tools/reopen284_report.py experiments/284 --output .local/check284
```

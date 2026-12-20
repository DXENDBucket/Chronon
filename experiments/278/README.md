# 278 · 撤掉单格读取再冷启动

[计划](Plan.md) · [版本与输入世界摘要](runs/manifest.json) · [每站的旧盘、现场和新盘](site.csv) · [完整背包与库存核对](../../tools/return273_report.py) · [结果](restart.csv) · [鼠标回执](guard.csv)

## 双人回到正常停止的世界

启动前按计划选定四份存档。复用 [273](../273/README.md) 的冷启动驱动和同版本独立服，原排序、原碰撞、无单格代理。用两份独立 Minecraft Java 1.21.1 客户端本地重连，仍有进程内鼠标保护。两个测试用户都在线时，脚本命令传送第二人逐站查已加载方块，未再次放砖。核对原生模组加载、端口与账本，执行 save-all flush 并正常停服，再解析存档。

|来源|现场石砖|背包石砖|工厂实物|仍归原生仓|玩家数|
|---|---:|---:|---:|---:|---:|
|275 · 0EM|2|5|40,960|0|2|
|276 · 0EM|7|0|40,960|0|2|
|277 · 0BM|1|6|40,960|0|2|
|277 · 1BM|7|0|40,960|0|2|

28 个位置各自旧盘、现场与新盘相同，包含 11 个失败站点仍为空气。两名玩家完整 Inventory NBT 与工厂原生账本各自相同。正常停服点可用，没有要求不同游玩历史产生相同存档。未覆盖进程中断、掉电、备份错配或网络重连时的在途操作。

八个测试客户端有 8 次锁定、16 次跳转请求在客户端内部被拦截。该轮不再轮询系统剪裁矩形，系统观察只见 [276](../276/README.md)。

## 重跑

依次按 [275](../275/README.md)、[276](../276/README.md) 与 [277](../277/README.md) 重采，保留隔离缓存及其同级 results-newNNN。完整世界只在仓库的 .local 下。下列最后一行可只用公开的必要记录复核，不需游戏资源。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/reopen278_runs.py .local/results-new278/runs .local/new278 $mc $jar $version .local/new275 .local/new276 .local/new277 --port 25278
python -S -X utf8 tools/reopen278_report.py .local/results-new278 --output .local/results-new278 --refs .local/results-new275 .local/results-new276 .local/results-new277
python -S -X utf8 tools/reopen278_report.py experiments/278 --output .local/check278
```

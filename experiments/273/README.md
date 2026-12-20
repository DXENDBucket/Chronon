# 273 · 退回原调度冷启动四个完整世界

[预案](Plan.md) · [运行清单](runs/manifest.json) · [重开](restart.csv) · [逐站](site.csv) · [工厂](stock.csv)

从 [270](../270/README.md) 和 [272](../272/README.md) 各取事先指定的首对停服世界。只复制正常保存并停止的整份世界。复制前后核对全目录文件摘要，启动前提取并对照原归档的七个目标区块、两个仓库区块、原生账本和两位玩家。用同一 Minecraft Java 1.21.1、JDK 21.0.9、七个独立编译的实验模组，无调度改造、空区捷径、预装手持砖或放砖脚本。沿用仓库实验宿主的检查点和完整性检查，独立回环地址，非公开多人服。

每次启动两个原版客户端进程，使用先前离线测试身份。服务端按原顺序将移动者传送到七站，仅在目标已加载时读取实物，检查应有位置确为砖或空气。两名玩家仍在线时查账、执行 save-all flush，正常离开再关服。重开后的观察由服务端命令完成，没有伪造客户端点击。原始回执见 [B0](runs/B0.txt)、[E0](runs/E0.txt)、[P0](runs/P0.txt)、[P1](runs/P1.txt)。

|来源|停服前调度|七站建成|两背包余砖|工厂实物 / 原生余量|
|---|---|---:|---:|---|
|270 0BM|原扫描、原池|6|1|40,960 / 0|
|270 0EM|受控空区、原池|3|4|40,960 / 0|
|272 0EM|受控空区、原池|3|4|40,960 / 0|
|272 1EM|受控空区、直接排序|7|0|40,960 / 0|

28 个落点的重开实况、前后存档完全对应。两玩家生存模式及 Inventory 标签前后一致，七块测试砖都可对账。原生账本 NBT 相同，按 [212](../../tools/bin212_report.py) 核对 1,024 条路由和过滤、桶与漏斗内容、比较器最终信号。没有再次出库。落点差异真实留在各自的世界，恢复检查并不能证明两台服应产生同样的结果。

**边界**　可从这些干净停服点撤下实验排序器继续游玩。只检验所列实物、玩家库存、原生状态和取样落点，没有验证完整红石波形、任意模组或断电恢复。没有新安装器，未打开玩家世界。

## 复现

先按 270 和 272 的命令保留各自缓存及同级 results-new270、results-new272。新采集要用该批自己的原始结果，不可把归档坐标结果套到另一批上。最后一条是归档独立复算，无需本地游戏。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/return273_runs.py .local/results-new273/runs .local/new273 $mc $jar $version .local/new270 .local/new272 --port 25273
python -S -X utf8 tools/return273_report.py .local/results-new273 --output .local/results-new273 --first .local/results-new270 --second .local/results-new272
python -S -X utf8 tools/return273_report.py experiments/273 --output .local/check273
```

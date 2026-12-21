# 317 · 单刻距离拒绝后还能继续用物吗

[预案](Plan.md) · [实服](../../tools/walk317_runs.py) · [核验](../../tools/walk317_report.py) · [清单](runs/manifest.json)

从 316 首对两份完整世界关服副本重启。不带提前刷新、额外发送和移动压力。Java 21，1.21.1 独立服，11 个原生模组，每服两名[受保护的游戏客户端](guard.csv)。服务端控制台带旅行者返回每站，脚本核对旧的四个砖位，检查 Z=6 仍空。实际客户端步行各两次跨界并返回第七站，另给副手一块，放在 Z=6。重新保存后核对玩家、工厂物品和原生账本。

[原有建筑](site.csv)分别 14、11 块，[背包与续建](restart.csv)分别剩 14、17 块，每份世界原持有与建成共 28 块。单刻拒绝没有留下额外方块或扣除砖。两次折返路线各 133 个输入点，未瞬移越界。再次保存实存 15、12 块。两服[实物](stock.csv)各 40,960 件，与前次存档一致。验证了正常关服后的继续建设。未试断电、客户端崩溃、跨公网或无脚本操作。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/walk317_runs.py .local/results-fresh317/runs .local/fresh317 $mc $jar $version .local/fresh316 --port 25317
python -S -X utf8 tools/walk317_report.py .local/results-fresh317 --output .local/results-fresh317 --ref .local/results-fresh316
python -S -X utf8 tools/walk317_report.py experiments/317 --output .local/check317
```

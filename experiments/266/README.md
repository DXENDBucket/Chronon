# 266 · 两个客户端，七次放砖，五件落地

[方案](Plan.md) · [逐站操作](action.csv) · [实物](bricks.csv) · [完整间隔](trial.csv) · [版本与原始数据](runs/manifest.json)

**收到、能用、开始模拟是三个不同条件。** 两个实际客户端进入生存世界，沿用 [263](../263/README.md) 的快照、输入、交付和恢复。第 80 个控制点由测试服给移动玩家主手七件石砖。玩家的真实客户端第一次接受每个远端中心列后，用原版 MultiPlayerGameMode.useItemOn 对旁边草方块的顶面放砖。脚本直接调用客户端游戏入口，使用正常发包、服务端检查、扣件和保存，没有人类键鼠或服务端代放。失败不重试。这个负载和 263 分开，只跑 B、E 各一次。

- 两服都在七站及时应用区块，点击时客户端 X 与传送实址相合。客户端预测 14 次成功，服务端 ServerPlayerGameMode.useItemOn 只返回 10 次 CONSUME。每服扣件从 7 下降到 2，五个不同地点的实际方块位置和两份测试玩家背包合计验证守恒。两服的 40,960 件工厂库存另算。
- B 的列 96、224 没有服务端用物返回，客户端收到到下次传送仍约 483、183 ms。列 128、192 没有在离开前记录到中心模拟却已建成。E 的 32、128 均收到且已开始中心模拟，仍未建成。两组不能逐站互换。仅看预测或模拟数都会误判。当前探针没抓到包在宿主入口的具体去向。
- E 四周 14 个远区走空判断，首访同步取列总计 1,885.92 → 11.76 ms。完整均值 38.99 → 34.81 ms，P95 为 58.98 → 58.85，P99 为 71.21 → 63.86 ms。超 50 ms 的刻数 250 → 236。停发后主线程分配 6.99 → 22.44 GB。首次预测含反射和类初始化。跨进程时间仅按墙钟估计。一次对照不足以归因。

首版探针在 aqw 返回点试图取局部变量，JVM 验证时该分支的槽已失效。测试服在正式采集前以 VerifyError 退出。改为入口记参数，返回只读原结果，重置工作目录后重跑。移除实验代理回退。

## 复现

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/place266_runs.py .local/results-new266/runs .local/new266 $mc $jar $version --reference .local/loop214a/seed --port 25266
python -S -X utf8 tools/place266_report.py .local/results-new266 --output .local/results-new266
python -S -X utf8 tools/place266_report.py experiments/266 --output .local/check266
```

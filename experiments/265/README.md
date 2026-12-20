# 265 · 远方生成时交付，重开后还能取到同一账本吗

[预案](Plan.md) · [固定时序](timeline.csv) · [观察](observed.csv) · [实际写入](marker.csv) · [重启](cold.csv) · [运行版本](runs/manifest.json)

三次复用 [254](../254/README.md) 付款后的同一世代，挂 257 的测试装置和 11 个原生模组。都是 normal/burst 的固定工厂输入。shadow 为旁路，control 为原读取，lease_burst 是 257 重启夹具指定的目录名，实际使用 E。三份指令内容完全一样，都没有预测票。另在第 225 刻对远方 (8192,−60,0) 主动加票，303 刻放蓝冰，304 检查，306 撤票。这是有明确控制台授权的额外功能检查，未混入 263 性能实验。无客户端。

- [四个区域](proof.csv)均为空，S 保留全部，E 每区只保留第一列。两次审计各 791 次提交，没有可疑标签。三份关服记录都包含正确位置的蓝冰。原版读取冷重开 E，先核对工厂，再让宿主重读蓝冰，关服回读仍然存在。三份 LastUpdate 为 308、308、307，冷启动后为 368。
- 每服 60 次观察。加票前没有提前暴露 WAIT。加票 236，修线 259，换滤 275，撤票 292。B 和 E 在 240 同见断路，S 到 248 才见。245 刻请求 1011 已经都能读，但 S 仍返回 CHUNK/STALE，另外两服是 CUT/KNOWN。这种分歧在 [259](../259/README.md) 同输入复跑时已出现，不能证明观察无扰动。
- 三次都在 264、280 完成两笔实物交付。四个工厂区块、14 桶、比较器、线路、余额、末笔回执与独立账本通过原验收。冷启动后仍由 6 号口持有第 280 刻的回执，新增入账零。只验证正常保存和退出。没有异常掉电原子性或任意模组保证。

## 复现

使用已有 254 隔离工作目录。若重制另一份初始化世界，附加 --new-hold，按新快照解释。移除额外代理即可回退。

```powershell
python -S -X utf8 -u tools/cold265_runs.py .local/results-new265/runs .local/new265 .local/game254a-relay/relay/relay --port 25265
python -S -X utf8 tools/cold265_report.py .local/results-new265 --output .local/results-new265
python -S -X utf8 tools/cold265_report.py experiments/265 --output .local/check265
```

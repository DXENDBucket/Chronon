# 330 · 撤下直接回复后，原存档能否继续使用

[计划](Plan.md) · [运行清单](runs/manifest.json) · [逐站建筑](site.csv) · [移动与存档](restart.csv) · [用物时序](click.csv) · [工厂](stock.csv)

从 [329](../329/README.md) 的 0BM、1BM 停服副本分别冷启动。撤下候选改写，保留 [320](../320/README.md) 的被动观察。先核对原七站建设和生存背包，再停止传送。两名客户端均有[鼠标保护](guard.csv)。给旅行者副手另加一块，步行越过边界再折返，实际右击后再次保存。

|记录|A0，原 0BM|A1，原 1BM|
|---|---:|---:|
|原建筑 / 背包|14 / 14|14 / 14|
|步行采样 / 过界|133 / 2|136 / 2|
|最远 Z / 折返 Z|17.723 / 6.526|17.920 / 6.526|
|入队返回至队首记录|10.4 μs|13.7253 ms|
|入口至主线程处理|38.9 μs|13.7409 ms|
|再存建筑 / 原背包|15 / 14|15 / 14|

A0 在等待下一刻期间入队并处理。A1 在刻内入队，到等待下一刻期间才处理，两次均在入队后的第一次队列检查被看到。两服末站位图由 3 变为 11，其余站不变。每服工厂 1,024 条路径、40,960 件实物，与账本一致。

只验证这两份存档和两次步行建设。329 未能放下第二圈最后一块砖的是 2BM，本轮没有重开该服。

## 复现

第一条按存档、回执和 329 的原始清单离线核对。重新采集需 [329 的隔离环境](../329/README.md#复现) 和首对停服副本，两名客户端都要启用鼠标保护。步行用物计时从包进入服务器开始。连续传送首次用物从传送命令开始，含客户端等待与操作，两者不计算加速比。

~~~powershell
python -S -X utf8 tools/walk330_report.py experiments/330 --output .local/check330
python -S -X utf8 -u tools/walk330_runs.py .local/a330/runs .local/a330-cache $mc $jar $version .local/a329/cache --port 25330
python -S -X utf8 tools/walk330_report.py .local/a330 --ref .local/a329/results-cache --output .local/a330/tables
~~~

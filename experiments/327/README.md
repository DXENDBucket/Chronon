# 327 · 撤下变级实验以后，仍能步行续建

[预案](Plan.md) · [来源与指纹](runs/manifest.json) · [原站点](site.csv) · [轨迹](restart.csv) · [点击](click.csv) · [库存](stock.csv) · [保护记录](guard.csv)

复制 [326 首对](../326/README.md) 完整停服的世界，在两个独立的标准工厂服冷启动。撤下列表转移、提前刷新、轮换驱动和身份探针，只保留 [320 的被动观察](../320/WalkTrace.java)。对照保存时两个玩家文件、工厂账本、七站占用和重开后实物。每服两名生存玩家重新连接。

|世界|重开时建筑 / 原背包|步行点击入口至执行|再次保存后建筑 / 原背包|
|---|---:|---:|---:|
|A0，原 0BM|14 / 14|24.9 μs|15 / 14|
|A1，原 1BM|14 / 14|24.4 μs|15 / 14|

传送核验七站后停止传送。另给副手一块砖，玩家从末站步行至 Z=17.723，再折返到 6.526，各 133 个移动采样，跨界两次。两次用物均在服务器等待下一刻期间进入队列和执行。末站位图各从 3 变成 11，其余位置不动，额外两块均已消耗。两份工厂实物与账本都为 40,960 件。

这两次点击验证普通移动后的实际操作和再次保存。计时从用物包进入服务端开始。326 的首访耗时从命令开始，包含地形等待及客户端操作。不能将两种时长相除作为加速比。

~~~powershell
python -S -X utf8 tools/walk327_report.py experiments/327 --output .local/check327
~~~

重采仅在 326 同样的隔离环境中进行，需有停服副本和同级 results-cache。客户端参数见 [318](../318/README.md)。

~~~powershell
python -S -X utf8 -u tools/walk327_runs.py .local/a327/runs .local/a327-cache $mc $jar $version .local/a326/cache --port 25327
python -S -X utf8 tools/walk327_report.py .local/a327 --ref .local/a326/results-cache --output .local/a327/tables
~~~

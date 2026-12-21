# 302 · 一处地形要等另一处区域的写入

[预案](Plan.md) · [投递与运行](Handoff.java) · [版本](runs/manifest.json) · [阻塞链](blocking.csv) · [前驱汇总](prior.csv) · [超过 1 ms 的前驱段](long.csv) · [复算](../../tools/queue302_report.py)

**一个真实反例足以否定只缩短本次投递到线程开始运行的方案。** 本服七站首访同步取列 2,753.06 ms。原任务自身等位图 1,772.40 ms，前批任务等位图且中心已经入队 900.90 ms，剩余 79.76 ms。两种已归因等待里，2,332.16 ms 发生在某格开始请求至给实际处理它的那一棒投递执行权之间。仅 111.40 ms 是该棒获得执行权至开始运行。本格处理合计 21.33 ms。

## 证据强度

沿用 [301](../301/README.md) 的原时间门与普通扫描，增加实际传给每个 I/O 邮箱的 Executor 上的连续授权编号，编号只在原邮箱拿到投递权时生成。用实际访问者绑定运行者，从选中的序号逆查同一邮箱前驱。53,293 次执行记录均有唯一编号。记录原读取方法已经把 Future 返回给调用者的时刻，此时读取肯定已提交。先后两个 Java 探针以进入与逆序退出互相核对。仅累加同步等待、生成因果链、请求已经返回 Future、同邮箱前驱操作四者的交集。没有跨线程估算不同任务的概率。

|前驱种类|相交段数|含执行准备等的交集 ms|其中请求已交、前驱仍在处理 ms|
|---|---:|---:|---:|
|1 选择性读取|33|0.50|0|
|2 完整读取|150|3.44|1.51|
|4 后台无待写|755|0.91|0.15|
|5 后台取出实际写入|3,297|2,327.31|2,317.91|

3,297 段实际写入全部与读取分属不同区域。例见邮箱 2 的 47,130，查询区块 (250,−31)，前一棒还在写 (137,1)，重叠 29.00 ms。跨区域比较只用于有坐标的操作，空后台的 (0,0) 是占位。类别 3 登记写未见交集。类别 5 从调用单项写入起到本次后台处理结束，含序列化、提交、回调和后续投递，不能直接称为磁盘时间。周期与墙钟不能分离硬缺页、系统调度与具体设备等待。缺口留待进一步诊断。绝不把本服前驱身份倒填给 297。

## 边界与决定

单服带探针，完整间隔均值 / P50 / P95 / P99 / 最大 29.32 / 19.30 / 61.03 / 100.78 / 946.73 ms，130/768 超过 50 ms，主线程 CPU 17.05 s，分配 23.16 GB。两次建设共 11 块、背包 3 块，182 次远站完整应用，工厂 40,960 件。最后卸载在第 772 刻。诊断不作为同负载性能比较。撤掉试验代理恢复原邮箱。

[Moonrise mc/1.21.1](https://github.com/Tuinity/Moonrise/blob/mc/1.21.1/src/main/java/ca/spottedleaf/moonrise/patches/chunk_system/io/MoonriseRegionFileIO.java#L1218-L1263) 按区域键组织有优先级的 I/O 工作。[C2ME ver/1.21.1](https://github.com/RelativityMC/C2ME-fabric/blob/ver/1.21.1/c2me-rewrites-chunkio/src/main/java/com/ishland/c2me/rewrites/chunkio/common/C2MEStorageThread.java#L37-L86) 在专用存储线程上管理待写集合和任务。两者仅作设计参照。先保留原邮箱和同步写入，研究让不需要读取记录的格子不进入这个互斥范围，优先重跑 262 与 282 的并发反例。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/queue302_runs.py .local/results-new302/runs .local/new302 $mc $jar $version --reference .local/loop214a/seed --port 25302
python -S -X utf8 tools/queue302_report.py .local/results-new302 --output .local/results-new302
python -S -X utf8 tools/queue302_report.py experiments/302 --output .local/check302
```

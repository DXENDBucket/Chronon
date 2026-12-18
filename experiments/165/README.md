# 165 · 耗尽后，零也是一种库存状态

[回调](observations.csv) · [注入中途](supply.csv) · [实际工作](work.csv) · [实服清单](runs/manifest.json) · [库存实现](Refill.java.inc)

**上桶空了仍能保留整批原料的读写约定。** 第 153 轮在每台 Finished 后清空对应槽，下一栈重扫全部上桶、漏斗、压机。本轮把原料数为 0 和没有接管库存分开表示。初次仍逐台核准。供料来源、物料类型和容量已知且排除外部写者时，后续不再重做整批准入。

|路径|实际补料接口|补料中途可观察性|补料后端额外标脏检查|
|---|---|---|---:|
|H|逐桶 isEmpty 和 setItem，逐台 new ItemStack|保留|原宿主 1,024 次|
|E|逐条新栈，按位置验证与提交到引擎|保留|每区块一次，共 16 次|
|C|一次完整范围注入|仅允许无中间读者的封闭写入|每区块一次，共 16 次|

E 要求从第 0 台按序传入相同的无组件圆石满栈。只接受数量值，无栈身份外借。中途已提交位置为 64，其余为 0。C 在同一刻发布所有位置。两者在返回前完成提交与区块标脏，均保留后续全部交付、事件与检查。H 使用原有逐槽入口，可分辨保留这个入口的代价。三者都只适用于已知封闭读者。未认证布局保持原路径。提交中途出现未知写入或取消违反实验约定，立即失败，禁止自动重放。

## 什么时候可以不清空

- 耗尽时，第 i 台的 Before 与 Finished 都还应看到一件。第 i+1 台开始后再读第 i 台才应为空。同一交付中的原料数由共同数量与当前下标给出。上一台、当前台和下一台的漏斗、机器和成品仍用[153 的语义](../153/README.md)。
- 在接管期，物理原料槽是私有读缓存，逻辑状态已于本刻提交。读者通过宿主访问、保存或退出时按当前数量生成正确内容。E 与 C 以每台一个 int 的代号避免把上一批次的栈重新交给新批次。退出时逐槽展开，保留耗时。禁止读者保留跨调用的可变引用。H 依旧按宿主逐槽写入。不能用这项优化接管普通第三方容器。
- [DuckDB 1.5 的常量向量](https://duckdb.org/docs/1.5/internals/vector)为重复值只保留一份表示。本轮额外处理逐事件的部分更新和读缓存失效。[Lithium 的漏斗设计说明](https://github.com/CaffeineMC/lithium/blob/4fe343603cc0108a8125c5fbdfebe4124ea5988b/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/README.md)提到库存修改计数和比较器信号约束，原文标注可能过时。本轮以封闭写入权代替一般性的修改侦测。没有引入两者的代码。

## 真实独立服校验

1,024 条双栈线、16 区块，三个 JVM 各 1,033 刻、两类事件各 131,072 次。每组都比较 8 个交付时点 × 两类事件 × 三台机器 × 四处方块实体，共 192 份 NBT，与[149 的逐项对照](../149/boundary/0A149P.dat)逐字段相同。另测 H 和 E 在刚补完中间一台时的邻接读数，真实 NBT 为 64、64、0。所有路径提交后均为 64、64、64。三组各完成 2,048 次逻辑末件交付，显式逐台耗尽清槽为零。逐次读回仍有缓存更新。此处保留完整参考保存，不作计时判断。

Windows 11、Core Ultra 7 255H、Minecraft 1.21.1、NeoForge 21.1.228、Java 21、G1 1–3 GiB，沿用[快照](../122/method.md)。[采集](../../tools/supply165_runs.py) · [复算](../../tools/supply165_report.py) · [损坏测试](../../tools/test_supply165_report.py)。

~~~powershell
python -S -X utf8 tools/supply165_report.py experiments/165 --output .local/check165
python -S -X utf8 -m unittest discover -s tools -p "test_supply165*.py"
python -S -X utf8 -u tools/supply165_runs.py .local/new165/runs
python -S -X utf8 tools/supply165_report.py .local/new165 --output .local/new165/results
~~~

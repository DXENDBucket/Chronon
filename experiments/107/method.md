# 107 · 续料跨栈与慢刻观测

基于 [106](../106/method.md) 的隔离服。61,440 条线，首次上桶 64 件，512 刻在计时内给每个已空上桶加 64 件。漏斗照常推拉，两层成品栈全槽核验，不清空成品。总长 1,033 刻。正式从 121 起取完整 40 刻窗，尾部留足下次交付前的追赶观测。每刻断言事件、真实路径、共同推进与标脏次数。补料的每个 setItem 额外带来一次上桶标脏。每个进程独立冷启动。此轮为单次诊断，不做性能胜负比较。

[ChunkMap 探针](Chunks107.java)记录主世界目标区块实际 ChunkSerializer.write 的首尾及 [观测器](Writes107.java) 收到的所有维度 ChunkMap.write 请求与 future 完成计数。队列估计为这些调用尚未回调的数目，合并写入时不等于物理操作数。不修改 future，不附加刷新或强制持久化。沿用[第 23 轮对 Moonrise v1.2.1 的记录](../23/method.md)，不改变写入同步策略和原宿主压缩格式。

增加 JVM GC 暂停日志，保留 pause 原行，不在刻内读管理指标。启动、结尾各夹读一次 uptime，按毫秒截断与两侧 nanoTime 求可行偏移交集。将日志时间戳当作暂停结束估计，减持续时间求开始。possible 为任一可行偏移下可能重叠，overlap 为全部偏移下都重叠。两者都忽略了打点滞后和时长舍入，不用来断言因果。Sol 参与时钟误差与取样设计。不同强度探针和新增 GC 日志不能与第 104 轮直接相减。

[采集](../../tools/batch107_runs.py) · [离线复算](../../tools/batch107_report.py) · [测试](../../tools/test_batch107_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-107` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/batch107_report.py experiments/107 --output .local/check107
python -S -X utf8 -m unittest discover -s tools -p "test_batch107*.py" -v
python -u -S -X utf8 tools/batch107_runs.py .local/new107/runs
python -S -X utf8 tools/batch107_report.py .local/new107 --output .local/new107/results
```

# 110 · 长尾可由哪些已知重叠解释

[结果](README.md) · [输入](../../tools/cancel110_runs.py) · [分析](../../tools/cancel110_report.py) · [测试](../../tools/test_cancel110_report.py)

重放[108](../108/method.md)长期生产的正式样本，保留补料、存盘和所有超时。先看同步交付与普通刻，再问慢刻是否与 JVM 暂停、区块编码、前刻写入积压或补料同时出现。

互斥分组优先次序为补料、全服保存、当刻目标编码、GC 所有对齐都重叠、GC 可能重叠、前刻尚有写入、均未命中。另存每个重叠指示量的独立汇总，不能跨行相加。只针对相同的交付类别比较。若前刻没有任何积压变化则不能判断写入的尾部风险。时间标签和队列读数受观测位置限制，关联不能归因。Sol 提出按前刻积压而非当刻末积压分层。最后按同步类别的最高 1% 形成极端样本，报告可观测覆盖率。

在标签 `experiment-110` 根目录离线复算。环境和原始轨迹继承自文中所列采集，未重启宿主。

```powershell
python -S -X utf8 tools/cancel110_report.py experiments/110 --output .local/check110
python -S -X utf8 -m unittest discover -s tools -p "test_cancel110*.py" -v
```

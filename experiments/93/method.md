# 93 · 按真实轨迹计算可达预算

[结果](README.md) · [输入](../../tools/sample93_runs.py) · [分析](../../tools/sample93_report.py) · [测试](../../tools/test_sample93_report.py)

[第 92 轮](../92/method.md)四个关闭资源采样的优化进程，每个正式 360 刻、45 次交付。重验清单和轨迹，保留全部先后关系。问题是只让某一类 Tick 的方块实体循环加速，哪些预算在固定其余成本的模型下仍达不到。

把每刻墙钟记作 W，全部维度的方块实体段记作 B，其他工作 R = W − B。分别对交付与普通刻设置剩余比例 x、y，计算 R+xB 或 R+yB。固定 R，假定没有新增检查、迁移或回退成本，不推算缓存、GC 和调度的联动。绝对的 0 成本是反事实，不曾跳过实际生产任务。

同一加速比例时，在千分比网格上二分求满足整刻均值 10、1、0.1 ms 和同步交付均值 50 ms 的最大保留比例。另加全部正式样本 P99 ≤ 50 ms 的约束，使用最近秩。0 表示只能彻底消除或更细粒度，−1 表示本模型中不可行。先看每个进程，再看合并样本。frontier 表对交付保留比例扫描，求普通推进最多能保留多少，mean_only 也要求交付均值达标。Sol 参与反事实与限制条件审查。

在标签 `experiment-93` 根目录离线复算。环境和原始轨迹继承自文中所列采集，未重启宿主。

```powershell
python -S -X utf8 tools/sample93_report.py experiments/93 --output .local/check93
python -S -X utf8 -m unittest discover -s tools -p "test_sample93*.py" -v
```

# 61 · 预设对照

[结论](README.md) · [切换](Gate61.java) · [试验路径](Progress61.java) · [采集](../../tools/cross61_runs.py) · [复算](../../tools/cross61_report.py) · [测试](../../tools/test_cross61_report.py)

沿用[第 60 轮](../60/method.md)原版独立服环境与固定布局限制。每台压机预置 48 件，55,296 条线从同一快照一次建完。4 个独立 JVM，各 128 刻预热、256 刻正式。每块 16 刻同时交付两次。P 和 Q 的标签在计时前映射到同一值。B 访问 IdentityHashMap 并累计命中数，仍执行全部通知。C 查表命中时只标脏，另记跳过数。命中、跳过量逐刻输出。运行开销包括分支和计数。P 也已安装重定向，仅用于进程内拆解，未重测冷部署。

每进程四行 PQCB、QBPC、BCQP、CPBQ，按进程号循环移位。每行内的 12 种有向相邻组合在四行合计各出现一次。每个标签在同一进程的四个位置各一次，在各进程同一绝对位置各一次。行间衔接不保证相邻平衡。方案固定，不假设独立随机抽样。参考 Sol 建议，保留各块 GC 累计变化与所有慢刻，不直接扣 GC 时间。

按完整进程各 64 刻均值取 B−P 为查表路径开销，B−C 为条件跳过的节省，P−C 为净节省。P−Q 作同代码负对照。主分析保留预热后的全部样本。探索性选题规则为 4 个进程中至少 3 个同向，平均差的绝对值超过各进程 P−Q 绝对差的最大值才称为超过本次标签波动。再拆普通推进和完工检查，单列 16 刻块和每四块内的差。不由此推断动态场景或稳定容量。

## 验证范围与复现

先运行专门的 96 刻观察服，每臂让同一压机经历红石块、带回调的供电块、红石块各 8 刻。检查标脏、通知和实际收到的回调、库存与进度。主测没有回调计数器，沿用第 59 轮的逐刻事件次序和实物审计。时间、CPU、分配和队列口径见[容量方法](../59/method.md)。每块保存 GC 和系统采样，预算余额只在连续全程计算。标签切换前的静态布局检查是共同准备，未重复向某一臂收费。清单见[环境与哈希](runs/manifest.json)。

在标签 `experiment-61` 根目录离线复算或使用[隔离服环境](../48/method.md)另建新目录重跑。每条线在整个观测期都实际生产，不能在动态玩家世界运行这个许可原型。

```powershell
python -S -X utf8 tools/cross61_report.py experiments/61 --output .local/check61
python -S -X utf8 -m unittest discover -s tools -p "test_cross61*.py" -v
python -u -S -X utf8 tools/cross61_runs.py .local/new61/runs
python -S -X utf8 tools/cross61_report.py .local/new61 --output .local/new61/results
```

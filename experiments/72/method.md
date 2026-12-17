# 72 · 活跃密度与交付相位

[结果](README.md) · [量测](Wheel72.java) · [模型](../71/Line71.java)

四个独立 Java 21 进程，4,096、61,440 和 122,880 台。场景 0 全空，1 每 64 台一台有料，2 全体有料且同步，3 全体有料，初始进度按序号模 8。各臂相同负载，不能用错峰代替同步。激活者预置 16 件。每个规模与场景 12 块，前 6 块预热后 6 块正式，三臂每块各 32 刻。六种顺序全部覆盖，按进程轮换。臂 0 逐台，1 推算进度但扫描截止表，2 八槽位图。每臂每个组合 768 个正式样本。独立内核，无模拟限速或其他队列。

建表含构造、装入、初始供电、确认干净，单列时间和分配，另按 32 刻摊销。计时内推进与提交并在 Before 和 Finished 分别做有序摘要，不取消。测后按块用参考重放，比对每刻产量与顺序摘要和期末全部输入、输出、供电、进度、双方脏状态。离线逐行检查交付数、配置及顺序一致性。出现计时粒度下的零值原样保留。CPU 为当前线程，堆峰值包含其他臂与重放。净差为前一臂减后一臂，四组同方向且分阶段解释一致才优先。Sol 分别起草基准和复算，复核后共用采集器。

[采集](../../tools/wheel72_runs.py) · [离线复算](../../tools/wheel72_report.py) · [测试](../../tools/test_wheel72_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-72` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/wheel72_report.py experiments/72 --output .local/check72
python -S -X utf8 -m unittest discover -s tools -p "test_wheel72*.py" -v
python -u -S -X utf8 tools/wheel72_runs.py .local/new72/runs
python -S -X utf8 tools/wheel72_report.py .local/new72 --output .local/new72/results
```

# 112 · 一条晚启动的生产线

同一 jar、同一份 16 区块世界、[106](../106/method.md) 的实际执行路径。给初始漏斗设置偏移，之后所有转移都由真实更新决定。aligned 同步，single 只有 0 号晚 1 刻，group 按实际顺序分成八组各 7,680 台，分别晚 0 至 7 刻。三轮轮换次序，每档三个新进程。全程扩展到 528 刻以收齐最后一件。所有输入均为每台上桶一整栈。逐刻从相位分布计算真实库存标脏、供电、传输、事件顺序摘要与剩余量，末尾核验全槽。

正式期与第 106 轮同为 121 至 480，每个八刻窗均交付 61,440 件。按绝对相位、整个周期和完整服务端分别报告。相位是新的输入，不把分散交付的时间当作同步交付成绩。检查是否因整组同质条件过严出现非线性退化。

[采集](../../tools/reach112_runs.py) · [离线复算](../../tools/reach112_report.py) · [测试](../../tools/test_reach112_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-112` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/reach112_report.py experiments/112 --output .local/check112
python -S -X utf8 -m unittest discover -s tools -p "test_reach112*.py" -v
python -u -S -X utf8 tools/reach112_runs.py .local/new112/runs
python -S -X utf8 tools/reach112_report.py .local/new112 --output .local/new112/results
```

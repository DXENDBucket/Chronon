# 73 · 高频写入会否抵消跳过扫描的收益

[结果](README.md) · [开关](Bursts73.java) · [共用基准](../72/Wheel72.java)

沿用[第 72 轮](../72/method.md)的机器、迭代数、顺序与审计，另开四个独立 JVM。每台都装入 16 件圆石，全部从进度 0、有电开始。每刻 t 在推进前翻转 m 台机器的供电，m 分别取 0、1、N/64、N/8、N，编号按 (1597k+811t) mod N，k 从 0 至 m−1。三个 N 均与 1597 互质。翻转、改期、回调和提交全计时。供电影响实际交付量，只比较同一场景的不同执行器，不能用减少产量换速度。每组按参考逐台重放核对产量、顺序与终态。额外成本含初始化摊销。同一场景 4 个配对都同向时才标明该方向，换号只能定位在相邻已测档之间或提示需要更多样本，不能据此假定单调。

[采集](../../tools/bursts73_runs.py) · [离线复算](../../tools/bursts73_report.py) · [测试](../../tools/test_bursts73_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-73` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/bursts73_report.py experiments/73 --output .local/check73
python -S -X utf8 -m unittest discover -s tools -p "test_bursts73*.py" -v
python -u -S -X utf8 tools/bursts73_runs.py .local/new73/runs
python -S -X utf8 tools/bursts73_report.py .local/new73 --output .local/new73/results
```

# 78 · 状态恢复一致时，何时合并

[结果](README.md) · [入口](Merge78.java) · [基准](../76/Stripe76.java)

沿用[第 76 轮](../76/method.md)的密集同步负载和四组配对，在 t 为 0、8、16、24 时，每 256 台中选第 7t 个槽，供电翻转后读出中间位模式，并在推进前复原。实际写 2N/256 次，三个实现都须返回相同中间值和提交结果。场景 0 不再合并、1 每刻、2 只在干预刻、3 只在 t=16 的干预后合并。均在编辑后、推进前做检查和合并。包括展开数组分配、扫描和回调。逐台对照不需合并。每个场景的输入和交付都一致，跨场景仍有热度差；用同批逐台对照估计波动。

[采集](../../tools/merge78_runs.py) · [离线复算](../../tools/merge78_report.py) · [测试](../../tools/test_merge78_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-78` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/merge78_report.py experiments/78 --output .local/check78
python -S -X utf8 -m unittest discover -s tools -p "test_merge78*.py" -v
python -u -S -X utf8 tools/merge78_runs.py .local/new78/runs
python -S -X utf8 tools/merge78_report.py .local/new78 --output .local/new78/results
```

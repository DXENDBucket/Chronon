# 77 · 写一个槽造成多少展开

[结果](README.md) · [入口](Scatter77.java) · [基准](../76/Stripe76.java)

沿用[第 76 轮](../76/method.md)规模、独立 JVM、预热和顺序。全部从进度 0 启动。场景 0 至 3 对应每刻翻转 0、1、N/256、N/8 个电源。索引按 (1597k+811t) mod N，含编辑、分裂、扩容和全部实际交付，不主动尝试重新合并。以展开组数与同一输入下的净耗时判断大组优势是否还能保持。产量受输入影响，不能跨场景比较速度。

[采集](../../tools/scatter77_runs.py) · [离线复算](../../tools/scatter77_report.py) · [测试](../../tools/test_scatter77_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-77` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/scatter77_report.py experiments/77 --output .local/check77
python -S -X utf8 -m unittest discover -s tools -p "test_scatter77*.py" -v
python -u -S -X utf8 tools/scatter77_runs.py .local/new77/runs
python -S -X utf8 tools/scatter77_report.py .local/new77 --output .local/new77/results
```

# 101 · 同一漏斗完成两步的代价

将[第 100 轮](../100/method.md)通过行为检查的分支放回[第 97 轮](../97/method.md)满规模三对 PC、CP、PC 的生产环境。P 固定为 97C 同一 jar，C 在压机完成后检查新条件并直接按顺序推拉。没有细分时钟。首刻原始吸入和最后两次耗尽收尾仍用宿主。每刻检查命中次数及所有真实事件、库存和标脏计数。首次遍历机会来自实际 ticker 列表，在首刻时钟内检查布局与能力，另列预热前认证和撤销。

[采集](../../tools/slots101_runs.py) · [离线复算](../../tools/slots101_report.py) · [测试](../../tools/test_slots101_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-101` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/slots101_report.py experiments/101 --output .local/check101
python -S -X utf8 -m unittest discover -s tools -p "test_slots101*.py" -v
python -u -S -X utf8 tools/slots101_runs.py .local/new101/runs
python -S -X utf8 tools/slots101_report.py .local/new101 --output .local/new101/results
```

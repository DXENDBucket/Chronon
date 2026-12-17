# 106 · 只绑定压机输出对象

沿用[第 104 轮](../104/method.md)固定输入和配对方法。顺序 PC、CP、PC，P 同一 104C jar。C 在布局认证时给每台压机记录一个到下桶的引用，改写三处对象查询，保留真实库存、事件、后置复核和 [105](../105/method.md) 的撤销路径。计入首次绑定，每次正式核验 45 次交付、每台每次成功三处命中。共用推进的普通刻不经过这些读取，作为负对照。

[采集](../../tools/unit106_runs.py) · [离线复算](../../tools/unit106_report.py) · [测试](../../tools/test_unit106_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-106` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/unit106_report.py experiments/106 --output .local/check106
python -S -X utf8 -m unittest discover -s tools -p "test_unit106*.py" -v
python -u -S -X utf8 tools/unit106_runs.py .local/new106/runs
python -S -X utf8 tools/unit106_report.py .local/new106 --output .local/new106/results
```

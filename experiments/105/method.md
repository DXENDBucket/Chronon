# 105 · 压机回调之后，能复用什么

沿用[103](../103/method.md)的 1,024 条线、用途和时序。P 是原始循环，C 叠加一条[从压机指向原输出桶的引用](Output105.java)，[计数器](Era105.java)只计真正复用的读取。只接管 advance 中查询当前机器和下方桶的三处 getBlockEntity，保留实际 Before、Finished 及回调后的存活、输入、电力、容量复查。布局变动后当次调用内就必须回退。

在第 16 刻第 3 台 Before 给输出 0 槽临时放 64 个石头，Finished 核对产物落在 1 槽并移除临时栈。第 4 台 Before 用新的空桶替换第 5 台原本空的桶。逐台逐刻检查实际物品总数，比较 41 刻事件与状态。两臂相同 jar，只有 C 建立绑定。仅允许通过已覆盖入口修改布局。引用可保留至解绑或对象销毁。

[采集](../../tools/era105_runs.py) · [离线复算](../../tools/era105_report.py) · [测试](../../tools/test_era105_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-105` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/era105_report.py experiments/105 --output .local/check105
python -S -X utf8 -m unittest discover -s tools -p "test_era105*.py" -v
python -u -S -X utf8 tools/era105_runs.py .local/new105/runs
python -S -X utf8 tools/era105_report.py .local/new105 --output .local/new105/results
```

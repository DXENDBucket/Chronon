# 111 · 固定 16 区块向下扩建

与[107](../107/method.md)的计时与状态检查相同，采用每台一整栈，共 521 刻。按[81](../81/method.md)将第一层移至 −58。保留实际充足的原料桶输入，与 81 预置压机的负载分开。三组采用轮换次序，每档在首、中、尾分别一次，独立进程从同一世界副本开始。先看 60 层，再看 70 和 75 层。已认证的供料规则要求上桶之上仍有空气方块，最顶端预留空间。没有横向扩大区块范围。每档检查正式期 45 次交付、40 刻窗和交付后 8 刻的恢复，不用峰值交付超时推断持续容量。

[采集](../../tools/stress111_runs.py) · [离线复算](../../tools/stress111_report.py) · [测试](../../tools/test_stress111_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-111` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/stress111_report.py experiments/111 --output .local/check111
python -S -X utf8 -m unittest discover -s tools -p "test_stress111*.py" -v
python -u -S -X utf8 tools/stress111_runs.py .local/new111/runs
python -S -X utf8 tools/stress111_report.py .local/new111 --output .local/new111/results
```

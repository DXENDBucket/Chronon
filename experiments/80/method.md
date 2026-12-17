# 80 · 刻边界交接

[结果](README.md) · [基准](Escape80.java) · [状态模型](../75/Packed75.java)

独立 Java 21 内核。61,440 台全体同步，初始 16 件，零进度、有电、干净。四个进程依次把引入可取消监听器的时刻置于 t=0、8、24、31，t 从 0 起计。每场景 12 个配对块，前 6 个预热，后 6 个正式，每臂每块 32 刻，按进程和块编号交替顺序。每臂 768 个正式样本，切换刻只有 24 个。臂 0 从头使用逐台参考执行器。臂 1 起初宽 256 共享状态，在指定刻推进前完整展开。该刻同时计入移交时间和分配。还记录各自初始化及填充的时间和分配，均摊 32 刻。四组净差同向时再优先。

每次 Before 和 Finished 各计一次摘要。切换前只允许已知的固定纯摘要。切换后，编号为 257 的倍数且 t 模 8 为 7 时取消 Before，机器 0 的 Before 也读取尚未推进的机器 1。下一刻正常重试。每组逐刻对比两臂事件数、交付、顺序及观察值，核对全部机器最终状态与时钟。Python 另按两类机器重算摘要和交付。不同切入时刻有不同事件轨迹，单独比较。Sol 起草测试和复算，已将初态填充计入建表测量。

[采集](../../tools/escape80_runs.py) · [离线复算](../../tools/escape80_report.py) · [测试](../../tools/test_escape80_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-80` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/escape80_report.py experiments/80 --output .local/check80
python -S -X utf8 -m unittest discover -s tools -p "test_escape80*.py" -v
python -u -S -X utf8 tools/escape80_runs.py .local/new80/runs
python -S -X utf8 tools/escape80_report.py .local/new80 --output .local/new80/results
```

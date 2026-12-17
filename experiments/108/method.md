# 108 · 持续补料两次自然保存

完全复用 [107](../107/method.md) 的独立服、共同推进和观测。61,440 条真实漏斗线各供 24 栈，首栈装入随后再加 23 次，每 512 刻到达一整栈。全程 12,297 刻，容器六面状态与首轮相同。每线成品 24 栈，另三槽应为空。每次补料的调用和标脏都计入该刻。正式期取从 121 开始且追赶窗完整的最长 40 刻整数倍。

本机 1.21.1 独立服字节码中 ticksUntilAutosave 初始为 6,000，tickServer 内实际进入 saveEverything 时记录，不改倒计时。区分触发保存、目标区块编码、全维度 ChunkMap 交给存储的 future 和观测时的完成数。未做额外刷新。没有用正常停服后的文件推断上一次自然保存的内容。单实例持续试验用来找失效和积压，不能估计进程间波动。

[采集](../../tools/guard108_runs.py) · [离线复算](../../tools/guard108_report.py) · [测试](../../tools/test_guard108_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-108` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/guard108_report.py experiments/108 --output .local/check108
python -S -X utf8 -m unittest discover -s tools -p "test_guard108*.py" -v
python -u -S -X utf8 tools/guard108_runs.py .local/new108/runs
python -S -X utf8 tools/guard108_report.py .local/new108 --output .local/new108/results
```

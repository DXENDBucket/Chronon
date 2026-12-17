# 98 · 一个区块在同一刻内会再次需要标脏吗

在[第 96 轮](../96/method.md)的真实回调和同一世界上加两个测试点。三次独立服使用同一个 jar，都启用直接分派。P 用宿主标脏，C 绑定 16 个区块且每次检查实时值，X 故意让每区块每刻只检查一次。每次从独立副本开始，结束恢复脏位。Sol 提议用同刻清位检查丢标记。

第 16 刻第 0 台 Before、1 台 Finished 中分别手动清掉第一个真实区块的 unsaved 标志，第 1、3 台 Before 检查，并置回真。没有调用真实保存或异步线程。X 只用于反例，不进入任何性能路径。第 4 台完成后这次移除第 6 台两侧红石块，第 19 刻恢复两侧。核对冷却、库存、事件与原循环恢复点。生成逻辑和额外测试代码都在采集脚本中。

[采集](../../tools/serve98_runs.py) · [离线复算](../../tools/serve98_report.py) · [测试](../../tools/test_serve98_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-98` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/serve98_report.py experiments/98 --output .local/check98
python -S -X utf8 -m unittest discover -s tools -p "test_serve98*.py" -v
python -u -S -X utf8 tools/serve98_runs.py .local/new98/runs
python -S -X utf8 tools/serve98_report.py .local/new98 --output .local/new98/results
```

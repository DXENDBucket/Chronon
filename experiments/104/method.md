# 104 · 七刻共用计算的整服性能

沿用[第 101 轮](../101/method.md)规模、规则、采样和窗口，顺序 CP、PC、CP。P 使用 101C 的相同 jar，C 增加[共同相位](../103/method.md)与失效检查。只在 8 至 504 的实际同步搬运全部成功且未发生暴露后，共同计算后续七刻。自然收尾的最后一件仍会在 520 刻交付。测试输入只有计数器断言依赖已知时序，候选执行不读取测试步号。

独立核验每刻的真实路径。共用计算时，原始逐台调用数和信号查询数均为零，记录实际共同相位，逐台写入状态，标脏检查为 16。交付、高频搬运和其余收尾按原规则核验。行为试验已单独比较过逐刻字段和回调，此处只看轻量计数、完整生产和最终每槽。建场和首次投料同前置于计时外，包含认证与撤销均摊，首刻额外扫描留在预热数据内。

[采集](../../tools/record104_runs.py) · [离线复算](../../tools/record104_report.py) · [测试](../../tools/test_record104_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-104` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/record104_report.py experiments/104 --output .local/check104
python -S -X utf8 -m unittest discover -s tools -p "test_record104*.py" -v
python -u -S -X utf8 tools/record104_runs.py .local/new104/runs
python -S -X utf8 tools/record104_report.py .local/new104 --output .local/new104/results
```

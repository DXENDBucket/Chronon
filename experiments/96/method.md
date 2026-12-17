# 96 · 当次回调撤销布局时的精确恢复点

先读取无直接分派的对照轨迹，发现原先的预计交付数 1,021 错了一台。相邻机器间隔两个方块，第 5 台东边的红石块仍在给第 6 台供电，实际交付 1,022。保留该反例，逐机断言第 16 刻的双侧供电效果。真正双侧断电另测。

同一 [95](../95/method.md) 的独立服、快照和版本，在 16 个区块中只铺一层 1,024 对，观察 41 刻。对照沿用原 ticker 包装，候选在相同 jar 上通过 plan 启用已认证的直接分派。用 [Bench49](Bench49.java) 记录八台的逐刻输入、储备、漏斗库存、工作进度、输出、冷却、最后处理时间和供电，外加全场顺序与状态摘要。验每个库存的类型、每台物品守恒与最后处理时间。摘要会碰撞，事件验证只包括测试监听器。这是行为试验，重读全场的开销不可用于测量性能。

第 16 刻第 0 台取消前观察第 1 台。第 1 台 Before 将第 2 台原料搬回来源的第二槽，Finished 再看第 0、2 台的进度。第 4 台 Finished 拆第 6 台电源。此时已完成四对再加一台压机。检查交还宿主后余下的漏斗和机器是否按原序各执行一次。第 19 刻复电，不自动授权。Sol 协助提出跨机读写与整段重放反例。

[采集](../../tools/view96_runs.py) · [离线复算](../../tools/view96_report.py) · [测试](../../tools/test_view96_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-96` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/view96_report.py experiments/96 --output .local/check96
python -S -X utf8 -m unittest discover -s tools -p "test_view96*.py" -v
python -u -S -X utf8 tools/view96_runs.py .local/new96/runs
python -S -X utf8 tools/view96_report.py .local/new96 --output .local/new96/results
```

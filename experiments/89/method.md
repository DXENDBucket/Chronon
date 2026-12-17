# 89 · 非空原料的专用传输路径

[结果](README.md) · [试取和每次标脏](../88/method.md) · [静态重定向](../87/method.md)

P 使用第 87 轮 C，保留成功静态标脏的重定向。C 增加第 88 轮的非空取料分支，调用发生在任何空源判定之前。复用令牌与来源引用，多一个每刻命中计数，保留试取单件的复制。每次搬运仍由当前漏斗在原时点发起并完成。所有组都沿用机器、上下桶与漏斗本体，受固定来源及无其他能力包装的边界约束。

与第 87 轮同一环境、顺序和统计口径。每臂独立三进程，两档各 193 刻，9 刻启动、64 刻预热、120 刻正式，正式含 13 次仍有推拉的交付和最后两次收尾。除第 87 轮全部断言，还要求 C 从 t=0 到 176 每八刻逐台命中，184 和 192 无命中。按 pairs.delta_net_us 计算双方均摊认证后的净收益。每档同时核对顺序和最终所有槽，性能服没有另装读数探针。

[采集](../../tools/drain89_runs.py) · [离线复算](../../tools/drain89_report.py) · [测试](../../tools/test_drain89_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-89` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/drain89_report.py experiments/89 --output .local/check89
python -S -X utf8 -m unittest discover -s tools -p "test_drain89*.py" -v
python -u -S -X utf8 tools/drain89_runs.py .local/new89/runs
python -S -X utf8 tools/drain89_report.py .local/new89 --output .local/new89/results
```

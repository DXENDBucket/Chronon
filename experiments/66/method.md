# 66 · 固定漏斗来源与进度通知的交叉对照

[结果](README.md) · [空桶证明](../65/Fast65.java) · [进度许可](../61/Progress61.java)

沿用[第 61 轮](../61/method.md)布局、逐刻完成量、16 刻切换和事件顺序验证，[第 62 轮](../62/method.md) H 处理器组。4 次独立进程各 128 刻预热、256 刻正式。四臂共用同一份固定 55,296 条线，输入预装在机器，真实漏斗逐刻运行，整个窗口上方桶为空。P 都关、Q 只开空拉取、B 只省进度通知、C 两种都开。各臂都装位图、漏斗字段和钩子，共担对象大小与维护，不能代替冷部署。逐刻验证进度命中和实际跳过量，漏斗改用全局合计，时钟和来源行为单独见[第 65 轮](../65/README.md)。

P−Q 和 B−C 分别衡量保留或省去进度通知时的空拉取收益。P−B 和 Q−C 衡量通知。正值代表后一臂更快。按各进程的 64 正式刻摊销一次绑定，C 比 P 额外再扣一次布局检查和撤销。四次净值均为正才优先推进，单列完工尾部。只对同一进程连续时间线核算预算，不把交错臂拼成持续容量。仅限静态封闭场景，观察窗口不含完整存盘。保留周期数、GC 与机器压力采样，未控制所有后台应用。采集期间同机有轻量文档和 Git 操作。

[采集](../../tools/pull66_runs.py) · [离线复算](../../tools/pull66_report.py) · [测试](../../tools/test_pull66_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-66` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/pull66_report.py experiments/66 --output .local/check66
python -S -X utf8 -m unittest discover -s tools -p "test_pull66*.py" -v
python -u -S -X utf8 tools/pull66_runs.py .local/new66/runs
python -S -X utf8 tools/pull66_report.py .local/new66 --output .local/new66/results
```

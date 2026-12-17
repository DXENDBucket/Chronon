# 86 · 成功搬运中途出现新邻居

[结果](README.md) · [重定向](Success86.java) · [受控写入](Trip86.java) · [计数口径](../83/method.md)

同一快照、三个独立服，各 121 刻。用本地 javap -c -p 核对 21.1.228 的 HopperBlockEntity.tryMoveItems。成功时进入 setCooldown(8)，随后静态 setChanged。重定向只在这个调用点重新检查世界、位置和令牌，仍标脏。失效时按原三个实参转发，不更改冷却。试验只在原版漏斗、仅通过 Level.setBlock 编辑的常驻布局成立。没有增加逐线状态。

三段各生产三件。沿用第 83 轮写入点，再额外在第一段 t=16 的 setCooldown 入口给漏斗安装传感器。此前两件搬运都可优化，本次实例标脏已发生，静态调用未发生。第二段 t=56 在 Before 内安装两个邻居，第三段已有观察者。ref86 只省实例通知，fast86 也省静态通知，bad86 删除写前撤销。所有探针都检查触发、逐刻状态、回调和到期交付。离线分别推算两个入口的有效期。三组为行为覆盖，不能推断平均速度。

[采集](../../tools/gather86_runs.py) · [离线复算](../../tools/gather86_report.py) · [测试](../../tools/test_gather86_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-86` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/gather86_report.py experiments/86 --output .local/check86
python -S -X utf8 -m unittest discover -s tools -p "test_gather86*.py" -v
python -u -S -X utf8 tools/gather86_runs.py .local/new86/runs
python -S -X utf8 tools/gather86_report.py .local/new86 --output .local/new86/results
```

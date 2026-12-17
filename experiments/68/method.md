# 68 · 供电已知与完工通知的交叉对照

[结果](README.md) · [撤销与资格](../67/Epoch67.java) · [电力重验](../67/Machine67.java)

沿用[第 66 轮](../66/method.md)的进程数、H 组、同一批 55,296 条线、交错顺序、预热、观察和逐刻校验。所有组都有[空拉取](../65/README.md)及对象字段许可的进度通知优化。四个标签含义改变。P 保留供电查询和全部完工通知，Q 只开供电许可，B 只免完工通知，C 两者都开。保留标脏、全部事件和库存提交。封闭限制与[第 67 轮](../67/method.md)一致，压测中所有布局检查应持续有效，不含动态世界。日志中的 CERT60 包括全部机器认证、BIND66 为漏斗绑定，均为 ns。

逐刻检查 mode 为 1，empty 为实际省略的空拉取次数。hits 为命中供电许可的次数，每台每刻一次，完工再一次。skipped 是省掉的机器通知，每刻一次，若免完工通知则每台完工再一次。store 为省掉的桶通知，每台完工两次。单独检查 32 个同步完工样本每臂的差。若净差 PC 四进程都正且完工平均也改善则优先将两者一起做持续容量测试。净差保守地把两臂共同的一次性准备全部计给 C，均摊到 64 刻。共用的对象字段、Mixin 和位图效果留给独立部署对照。

[采集](../../tools/power68_runs.py) · [离线复算](../../tools/power68_report.py) · [测试](../../tools/test_power68_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-68` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/power68_report.py experiments/68 --output .local/check68
python -S -X utf8 -m unittest discover -s tools -p "test_power68*.py" -v
python -u -S -X utf8 tools/power68_runs.py .local/new68/runs
python -S -X utf8 tools/power68_report.py .local/new68 --output .local/new68/results
```

# 87 · 漏斗成功时的最后一次通知

[结果](README.md) · [布局、成本及分段](../84/method.md) · [成功重定向的行为边界](../86/method.md)

与第 84 轮相同，三对新进程按 PC、CP、PC 运行，每档先 9 刻填充，64 刻预热，120 刻正式，每线交付 15 件。P 用第 84 轮 C，C 仅增加成功后的静态调用重定向。逐行先扣除 t=0..184 每八刻预期增加的每漏斗一次命中，再按第 84 轮同样的轨迹校验全部实例命中。t=184 只有推出，t=192 已无传输，保留每次区块标脏。Sol 起草驱动，本地校正 P 的构建、验证和哈希。

分开看每刻费用与正式连续搬运的 13 次同步尖峰。pairs.delta_net_us 计入双方一次性认证与释放差额，未安装行为测试用的 Trip86 或通知观察器。两边均走先前空拉取优化。新分支不增加每台机器的字段。

[采集](../../tools/renew87_runs.py) · [离线复算](../../tools/renew87_report.py) · [测试](../../tools/test_renew87_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-87` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/renew87_report.py experiments/87 --output .local/check87
python -S -X utf8 -m unittest discover -s tools -p "test_renew87*.py" -v
python -u -S -X utf8 tools/renew87_runs.py .local/new87/runs
python -S -X utf8 tools/renew87_report.py .local/new87 --output .local/new87/results
```

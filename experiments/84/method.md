# 84 · 运输侧通知的边际成本

[结果](README.md) · [上轮行为测试](../83/method.md) · [时钟和输入](../82/method.md)

完整独立服。沿用第 82 轮快照、上桶每线 23 件、两个规模、六个新 JVM 和 PC、CP、PC 顺序。**本轮 P 为第 82 轮 C**，C 叠加运输容器的实例通知优化。两边均启用同一组机器与下桶优化、空拉取和撤销检查。与第 83 轮的三件时间线对齐，逐刻核验首件、连续搬运、最后一次推送和空源对应的 pipe、raw 次数。保持宿主全部物品能力、冷却、静态通知和标脏。认证时增加一次全布局扫描，两种容器借用已有标记字段，不另存逐台表。封闭环境中不安装第三方监听器。

启动 9 刻，预热 64 刻，正式 120 刻，分 3 窗。比较仍实际推拉的 13 次、收尾 2 次及 105 个普通刻。每档检查顺序及终态。pairs 中 net_us 沿用把 C 的完整认证与撤销摊入正式窗口的保守算法，delta_net_us 再加回本轮 P 也要支付的费用，反映实际边际收益。认证与拆除位于输入切换时刻，不把平摊数当作真实分位数。P 已能通过的规模不适用旧表的恢复判据。

[采集](../../tools/chain84_runs.py) · [离线复算](../../tools/chain84_report.py) · [测试](../../tools/test_chain84_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-84` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/chain84_report.py experiments/84 --output .local/check84
python -S -X utf8 -m unittest discover -s tools -p "test_chain84*.py" -v
python -u -S -X utf8 tools/chain84_runs.py .local/new84/runs
python -S -X utf8 tools/chain84_report.py .local/new84 --output .local/new84/results
```

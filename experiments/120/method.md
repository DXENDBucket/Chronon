# 120 · 同样装满 23 栈，只换空槽位置

在[106](../106/method.md)真实 61,440 条生产线上，除相同的每台 64 件新原料，给每个下桶预放 23 栈各 64 件的石头。front 模式空槽在 0，late 在 23。各自产满第 24 栈，终态相同、总物品数相同。两种路径同 jar，P 原始 room，C 启用 [118](../118/method.md) 的满前缀证明。每种情况三个独立 JVM，启动顺序见采集脚本。没有用生产时间长短创造两种填充深度。保留宿主自动保存行为和所有回调。

按每臂 1,080 个正式刻，核验每台交付时 3 次对象读取、两次 room 跳过量以及最后全部 27 个槽。加入权限和初次预置成品的开销计入 cost_us，另报冷启动后的稳态窗口。每组比较前空和后空分别的 P 减 C，并报告两者之差。前空时 C 仍支付维护和分支开销。Sol 提议以同物品数量只换落槽位置，区分存档量和查找深度。

[采集](../../tools/limits120_runs.py) · [离线复算](../../tools/limits120_report.py) · [测试](../../tools/test_limits120_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-120` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/limits120_report.py experiments/120 --output .local/check120
python -S -X utf8 -m unittest discover -s tools -p "test_limits120*.py" -v
python -u -S -X utf8 tools/limits120_runs.py .local/new120/runs
python -S -X utf8 tools/limits120_report.py .local/new120 --output .local/new120/results
```

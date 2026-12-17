# 113 · 前组回调能否打断后组的共同推进

[第 103 轮](../103/method.md)的 1,024 台分为两个连续组，后 512 条线首个漏斗晚一刻启动。P 原循环，C 在 [106](../106/method.md) 上替换[共享相位](Phase103.java)。按实际次序到达组首才判断能否连续写回。每组只覆盖 8 个区块，按实际位置标脏。无观察区间的原字段当刻写回。候选保留全局撤销，直接取出、可变物品暴露或时钟变化使后续所有组都要回到逐对执行，布局撤销则从未执行位置恢复宿主。

第 16 刻前组的 1 号机 Before 读取后组 512 号进度和物品，使用真实 removeItem 将其转移到来源的第二槽，避免非零进度的空机器被存盘。若提前批写，应错误地读到 7。第 32 刻复用取消与改块试验。逐刻比较事件、状态摘要、库存和回调读值，确认每组在应该跳过包装时实际跳过。Sol 协助构造跨组依赖。

[采集](../../tools/switch113_runs.py) · [离线复算](../../tools/switch113_report.py) · [测试](../../tools/test_switch113_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-113` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/switch113_report.py experiments/113 --output .local/check113
python -S -X utf8 -m unittest discover -s tools -p "test_switch113*.py" -v
python -u -S -X utf8 tools/switch113_runs.py .local/new113/runs
python -S -X utf8 tools/switch113_report.py .local/new113 --output .local/new113/results
```

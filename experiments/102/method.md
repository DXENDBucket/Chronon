# 102 · 成功计数能否证明整组可同步推进

[结果](README.md) · [输入](../../tools/hot102_runs.py) · [分析](../../tools/hot102_report.py) · [测试](../../tools/test_hot102_report.py)

输入从[第 100 轮](../100/method.md)首次真实推入后的状态开始，重验旧引用与新槽分离、进度为零、冷却为八。只枚举下一次推进是否可按共同相位写入。

一到四台，已完成本次转运的目标可被较晚回调修改，或在后七次推进之前之一被外部修改。对每种位置枚举无干预、只读、取走、暴露引用再原地清空、改冷却、改已经脱离的旧引用、断电。其余台不变。单步标准为电力和原料都在才加进度，冷却减一，到零必须执行搬运，不模拟该步实际搬运的结果。

所有规则在断电时回退。hit 只看成功数，writes 再拦截直接取走和改冷却，exposure 还拦截返回可变栈。拒绝时按定义走参考，衡量错误准入和多余回退。完整枚举见 traces.csv。模型不覆盖多次组合干预、非法输入、并发或任意代码。Sol 提供持有旧引用和同刻跨机访问反例。

在标签 `experiment-102` 根目录离线复算。环境和原始轨迹继承自文中所列采集，未重启宿主。

```powershell
python -S -X utf8 tools/hot102_report.py experiments/102 --output .local/check102
python -S -X utf8 -m unittest discover -s tools -p "test_hot102*.py" -v
```

# 64 · 进度许可绑定在机器上

[结果](README.md) · [字段与重定向](Member64.java) · [接口](Stamp64.java) · [发放与撤销](Lifetime64.java) · [观察服](runs/observer64.csv)

沿用[第 61 轮](../61/method.md)的布局、机器、库存、时间块和交付要求，4 个独立 JVM，每次 128 刻预热、256 刻正式，每臂独立 64 刻。沿用[第 62 轮](../62/method.md)的 H 掩码，全程固定而非轮换。P 不查表，Q 查表但仍通知，B 身份表许可免通知，C 字段许可免通知。比较 B 减 C。若四次同向且平均改善超过每进程一次发放摊到 64 刻的平均开销，再优先考虑字段。拆开完工和普通刻。

两个许可共存，令对照访问相同堆上相同对象。字段只多一个对象引用，实际堆占用依对齐而定。沿用原先的布局和对象检查，之后再遍历对象写入本代标记，最后公布当前代次。清空时撤销代次，旧引用不能单独表示许可。释放后不必遍历字段清空，但该对照仍清理身份表。检查时长包含发放，不能把两者相加。单独把字段发放时间向 C 摊销属于额外成本，未从 B 减掉建表代价。未测彻底删除表后的效果。

观察服先按 4 条路径各跑 24 刻。每次切换供电方块前撤销，断言旧许可无效。每臂核对原红石块、记录回调的自定义块、再回原红石块的真实通知、进度和产量。只有阶段之间有显式撤销，开放世界中途改变邻居没有自动拦截。主测的整服计时、组件、交付事件、队列和顺序校验与第 61 轮相同。此采集器只归档逐刻时钟和 CPU 记录，窗口级系统负载和 GC 文件未保留，不能从它归因 GC。运行需[53 的 Windows 隔离服环境](../53/method.md)。

[采集](../../tools/stamp64_runs.py) · [离线复算](../../tools/stamp64_report.py) · [测试](../../tools/test_stamp64_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-64` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/stamp64_report.py experiments/64 --output .local/check64
python -S -X utf8 -m unittest discover -s tools -p "test_stamp64*.py" -v
python -u -S -X utf8 tools/stamp64_runs.py .local/new64/runs
python -S -X utf8 tools/stamp64_report.py .local/new64 --output .local/new64/results
```

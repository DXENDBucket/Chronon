# 75 · 将连续相同的机器作为一个状态记录

[结果](README.md) · [表示和切换](Packed75.java) · [行为校验](Validate75.java) · [参考](../71/Line71.java)

每台的输入、输出各占 7 位，进度 4 位，供电、机器脏、输出脏各一位。合法高位必须为零。每组宽度为 2 的幂且整除 N，一份 int 和一个可空的 int[] 引用，有差异才分配并复制整组。合并要求逐项全等。整组权威状态在层内唯一可写，读取直接看这一份。写入接口给出完整状态，调用方负责维护字段语义。状态不等的组逐台走相同的 advance。一次交付从已清进度的编码加 127，低七位减一、下一字段加一，只有输入存在且输出未满才允许。另置双方脏位。

每台只执行[第 74 轮](../74/method.md)那种固定且不取消的有序摘要。整组全相同时用对应宽度的固定仿射变换。封闭期内只允许在两刻间修改，不提供物品引用、外部事件或并发保存。需要其他监听器时必须在下一刻开始前一次性展开到 Eager，移交数量、供电、进度、双方脏状态和时钟。成功后旧表示拒绝所有状态访问和二次移交。没有身份引用存活到这一边界，机器与桶代次从新实例重新开始。时间上限与 Eager 一致。

4 个 JVM 共 32 个种子。128 台测宽 8、64，1,024 台另含 256。每次 128 刻；开头核对非法输入和同步交付，第 9 刻停电及塞满槽，第 16 刻末腾空，第 17 刻恢复并故意全组重置，后续随机编辑。编辑后的目标槽从参考实现导入，检验的是表示和每刻推进而非外部写入方。保留每次结果，JVM 内逐槽比对完整状态，按真实顺位比较事件摘要和交付数。终态展开验证，另做跨组回调。Sol 建议把时钟由引擎保管，另提供验证初稿；本地补充跨组事件数、随机终态展开与 256 宽。只测语义。

[采集](../../tools/cohort75_runs.py) · [离线复算](../../tools/cohort75_report.py) · [测试](../../tools/test_cohort75_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-75` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/cohort75_report.py experiments/75 --output .local/check75
python -S -X utf8 -m unittest discover -s tools -p "test_cohort75*.py" -v
python -u -S -X utf8 tools/cohort75_runs.py .local/new75/runs
python -S -X utf8 tools/cohort75_report.py .local/new75 --output .local/new75/results
```

# 163 · 两个同库存的成品桶可以有不同名字

[15 个跨刻切片](witness.csv) · [核对计数](checks.csv) · [实际标签](boundary/0A163C.dat) · [原始清单](runs/manifest.json)

**单看物品、数量和生产进度无法证明保存内容相同。** 在[157](../157/README.md)的 1,024 条双栈线中给同区块的两个成品桶额外命名。已知位置时只单独编码二者，仍然按原序生成整份列表。无法限定写入范围时撤销整个区块的优化。

|额外切片|每桶成品|写入位置集合|结果|
|---|---:|---|---|
|16|1|已知|两条例外|
|504|62|已知|两条例外|
|512|63|未知|整块回退|
|528|65|已知|两条例外|

- [测试注入](Names.java.inc)仅在这四次额外同步切片中设置 (0,4,0) 和 (6,4,2) 的名称 First、Second。用 finally 恢复，保存的列表保留到关服再解析。没有把有意错误的版本交给存储，也没有在玩家存档运行。
- 参考样本排除这两个位置。三次已知集合里，用普通样本改坐标与使用原生标签所得的 **六条记录全部不同**。按位置替换后，与宿主逐项生成的参考列表完全一致。位置未知的切片只走宿主路径，读回两个名字。其余 11 个跨刻切片均不带名字。
- 总计 80 次真实编码加 15 次额外切片。94 次生成冻结列表，逐字节比较 24,064 个方块实体。独立解析 15 份各 256 项的结果，检查每一处库存、位置、冷却、进度和名字。两类事件各 131,072 次。包含双算与改写，不能据此推断快慢。
- 例外集合来自显式受控的写入点。此处没有通用侦测器，未知行为由测试主动标记。仍要求有可用普通样本、例外不改库存与布局、读取无额外副作用。第三方随时能写组件时，默认保留原生逐项保存。

## 复现

同[快照](../122/method.md)，Windows 11、Java 21、G1 1–3 GiB、Minecraft 1.21.1、NeoForge 21.1.228。[命名探针](Name163.java) · [构建与采集](../../tools/names163_runs.py) · [复算](../../tools/names163_report.py) · [错名测试](../../tools/test_names163_report.py)。

~~~powershell
python -S -X utf8 tools/names163_report.py experiments/163 --output .local/check163
python -S -X utf8 -m unittest discover -s tools -p "test_names163*.py"
python -S -X utf8 -u tools/names163_runs.py .local/new163/runs
python -S -X utf8 tools/names163_report.py .local/new163 --output .local/new163/results
~~~

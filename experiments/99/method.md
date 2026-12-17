# 99 · 漏斗向自定义压机推入时实际走哪条路

重放[96](../96/method.md)宿主分支。加[库存见证](Dense99.java)，其他条件不变。与 96P 的全量共同字段对照。额外字段都针对 0 号站，在八行里重复。首刻检查压机顶面物品能力（0 空、1 SidedInvWrapper、2 其他）和上桶底面的精确 InvWrapper 身份（1 同一桶）。每刻前保留漏斗与上桶槽零的引用，刻末记录旧栈余量及与新槽的同一性。空栈单例可能相同，只判断有效推拉。

第 8 刻首次推入，压机每次 setChanged 进入已有拦截时，采集库存和调用帧分类。inventory 以百进位依次编码漏斗数量 × 10 加压机数量。path 依次记首先遇到的 setItem、tryMoveInItem、ejectItems 或 SidedInvWrapper，分别为 1 到 4。只保留数字，不收集原始堆栈。只做行为核验。对照[第 88 轮](../88/method.md)取入与[第 65 轮](../65/method.md)固定来源假设，以本机 NeoForge 21.1.228 的 HopperBlockEntity、VanillaInventoryCodeHooks、SidedInvWrapper 字节码核对。

[采集](../../tools/dense99_runs.py) · [离线复算](../../tools/dense99_report.py) · [测试](../../tools/test_dense99_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-99` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/dense99_report.py experiments/99 --output .local/check99
python -S -X utf8 -m unittest discover -s tools -p "test_dense99*.py" -v
python -u -S -X utf8 tools/dense99_runs.py .local/new99/runs
python -S -X utf8 tools/dense99_report.py .local/new99 --output .local/new99/results
```

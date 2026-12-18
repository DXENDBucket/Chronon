# 153 · 上桶最后一件应在什么时候清除

[第 504 刻切片](observations.csv) · [原始 NBT](boundary/0A153C.dat) · [工作量](work.csv) · [实服清单](runs/manifest.json)

**在当前台 Finished 返回后、下一台 Before 之前。** [150](../150/README.md)的三对交付一到清空上桶就退化。[152](../152/README.md)仍在此处一次恢复全部上桶。本轮让最后一件经过同一个交付循环，按台将实际槽位替换为空，不分配新的输入栈。上桶中剩余的那件属于漏斗，不能再为压机多生产一次。

|第 504 刻，中间台 Finished 期间|前一台|当前台|下一台|
|---|---:|---:|---:|
|压机进度|0|0|7|
|压机原料|1|0|1|
|漏斗库存 / 冷却|1 / 8|1 / 1|1 / 1|
|上桶圆石|0|1|1|
|下桶石头|62|62|61|

最后一台完成第 62 件并为漏斗补料后，上桶才全部为空。第 512 刻先真实补料，重新核准后继续。Sol 提醒检查把上桶提早清空的反例。[测试](../../tools/test_last153_report.py)用前一台已经为空的槽替换当前槽，复算必须定位到第 504 刻。只看刻末总量无法发现它。

单个 1,024 线的真实独立服，1,033 刻，131,072 件。同步前缀覆盖 126 批共 129,024 次，最后两批耗尽漏斗和压机仍交给原有路径。旧派发次数由 40,960 降到 36,864。9,058 次上桶同步降到 7,044 次，另有 2,048 次实际清空。每刻直接检查两套路径的真实操作计数，不再借用旧检查器的临时副本。逐个比较 192 份观察点 NBT 和[149 的 P](../149/README.md)，解码后完全一致。只适用于该实验的封闭、等量且没有外借的原料。只验证行为，未测速度。

## 复现

沿用 [149 环境](../149/README.md)。[实现与采集](../../tools/last153_runs.py) · [复算](../../tools/last153_report.py)。

~~~powershell
python -S -X utf8 tools/last153_report.py experiments/153 --output .local/check153
python -S -X utf8 -m unittest discover -s tools -p "test_last153*.py"
python -S -X utf8 -u tools/last153_runs.py .local/new153/runs
python -S -X utf8 tools/last153_report.py .local/new153 --output .local/new153/results
~~~

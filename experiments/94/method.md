# 94 · 漏斗和压机的嵌套抽样

首次对照的候选在 512、520 刻各命中 61,440 次已有空取料短路，内层吸入返回探针没有执行。原校验错误要求 960、964 次返回。缩小到这两刻后，按真实经过原方法的返回计数，并保留原短路计数验证。修正后重采全组。

沿用[第 92 轮](../92/method.md)候选、服务端、环境、输入、窗口和全部断言，三对 PC、CP、PC。P 不加探针且核验 jar 与 92C 相同。C 在 [Clock94](Clock94.java) 增加 advance、pushItemsTick 入口和返回探针，后一项包含 ejectItems 和 suckInItems。只适用于无嵌套机器、无递归搬运的服务端主线程。额外钩子改变编译和分配，配对表的差为 P 减 C。

按位置分 64 组，[Stride94](Stride94.java) 每刻选一组，每个八刻相位每周期右移一组，核验每刻抽样数量与内层调用次数。计时单位纳秒。各刻按实际采样数分别扩展到全场，再对正式期普通刻与交付刻分别求平均。外层包含内层时钟开销。另在每个外层入口测一次连续读钟间距，two_clocks 为两类合计外推。未校正内联、分支、时钟、GC 和调度，outside 为实测方块实体段减外推值，允许为负。只用于定位，不把差额直接归因于调度器，不混用 P 的总量。

[采集](../../tools/stride94_runs.py) · [离线复算](../../tools/stride94_report.py) · [测试](../../tools/test_stride94_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-94` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/stride94_report.py experiments/94 --output .local/check94
python -S -X utf8 -m unittest discover -s tools -p "test_stride94*.py" -v
python -u -S -X utf8 tools/stride94_runs.py .local/new94/runs
python -S -X utf8 tools/stride94_report.py .local/new94 --output .local/new94/results
```

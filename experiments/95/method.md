# 95 · 在真实方块实体列表上直接分派

与[关采样基线](../92/method.md)同一隔离条件和输入，三对 CP、PC、CP。P 使用第 92 轮 C 的同一 jar，C 加 [分派入口](Dispatch95.java)、[机器接口](Turn95.java)和[按序循环](Term95.java)。保留原有认证、标脏、逐次能力查询、事件和信号验证，另查逐刻进入新循环的次数。无额外细分时钟。

核对本地 NeoForge 21.1.228 的 Level.tickBlockEntities 字节码，取得 iterator 时 onLoad 与 pending 合并已经完成，tickingBlockEntities 为真。只接管固定快照的 16 个强加载区块。首次在刻内检查整个真实列表，逐项核对位置、类型、存活、世界引用、边界，必须恰好按已知顺序逐对排列。后续按列表身份、长度、布局代号、正常运行状态和每区块 shouldTickBlocksAt 判定。使用测试夹具已有对象数组。每台按原顺序调用真实 advance 和 pushItemsTick，库存和计时仍在原对象。万一实测发生块更新，返回从下一项开始的原列表迭代器。未捕获异常重试。Sol 提出跨机回调和副作用重放风险，另做反例。

仅限固定加载、世界边界不变、无侧路换绑、无玩家、没有其他监听者和计时工具的封闭实验。省去包装层重复的有效性与位置检查、逐对象性能追踪和包装器异常处理，这牺牲了 NeoForge 单对象计时与故障隔离。当前行为验证无法覆盖任意重绑、卸载或加载器插件。列表首检计入首刻，认证与释放另列。

[采集](../../tools/term95_runs.py) · [离线复算](../../tools/term95_report.py) · [测试](../../tools/test_term95_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-95` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/term95_report.py experiments/95 --output .local/check95
python -S -X utf8 -m unittest discover -s tools -p "test_term95*.py" -v
python -u -S -X utf8 tools/term95_runs.py .local/new95/runs
python -S -X utf8 tools/term95_report.py .local/new95 --output .local/new95/results
```

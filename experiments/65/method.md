# 65 · 固定来源的提前返回

[结果](README.md) · [场景](Probe65.java) · [绑定与验证](Fast65.java) · [注入点](Pull65.java) · [冷却只读访问](Cool65.java)

在 [48 的隔离快照](../48/README.md)的主世界强加载测试站。NeoForge 21.1.228、Minecraft 1.21.1、Java 21，统一参考 jar。两臂都在真实漏斗上装 [Store65](Store65.java) 并绑定，每个漏斗多一个来源引用和一个试验计数。基线不装拦截和位图。候选额外替换木桶槽列表为 [Tracked56](../56/Tracked56.java)，每桶一个 27 位掩码和列表对象的额外字段。每次 pull 都重读所有可能非空槽，包括计数可原地变化的栈。未知、被移除、有待解包战利品、来源非空或未绑定都走宿主。

绑定只在已知位置、精确木桶类型与向下 InvWrapper 指向同一对象时建立。额外要求隔离场景能力提供者恒定、原版桶和漏斗、不卸载、同一漏斗对象不换位。替换来源后旧引用会保留到重新绑定或销毁漏斗，在动态世界中需先实现撤销与解除引用。不能从一次能力识别推断未来行为。严禁在第三方环境直接启用。

参考同版本 [NeoForge 补丁](https://github.com/neoforged/NeoForge/blob/751c990308cb2002327d4dd473d029d47dd90528/patches/net/minecraft/world/level/block/entity/HopperBlockEntity.java.patch#L11-L28)与[物品钩子](https://github.com/neoforged/NeoForge/blob/751c990308cb2002327d4dd473d029d47dd90528/src/main/java/net/neoforged/neoforge/items/VanillaInventoryCodeHooks.java#L169-L181)，空的能力容器已有确定的失败结果。对照 [Lithium 0.15.4 的库存检查](https://github.com/CaffeineMC/lithium/blob/4fe343603cc0108a8125c5fbdfebe4124ea5988b/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/HopperBlockEntityMixin.java#L709-L854)与[休眠和冷却](https://github.com/CaffeineMC/lithium/blob/4fe343603cc0108a8125c5fbdfebe4124ea5988b/common/src/main/java/net/caffeinemc/mods/lithium/mixin/world/block_entity_ticking/sleeping/hopper/HopperBlockEntityMixin.java#L71-L104)，本轮只提前结束 suckInItems，继续每刻运行漏斗，保留推出、拾取和时钟。未复制上述项目实现。

各服独立启动。从第 40 刻放置起连续 24 个自然刻，服务端 Pre 给输入，Post 记录，不手动调用漏斗 Tick。逐站核对时钟、冷却、跳过次数和库存。所有非空栈必须为无附加组件的单件圆石。直接拾取试验在 Pre 调用真实 entityInside，未运行落物物理。首次调试基线缺少退出调用，终止后补齐，三个正式实例全部正常保存退出。研究助手给出探针及独立模型初稿，本地核对并重放。

[采集](../../tools/link65_runs.py) · [离线复算](../../tools/link65_report.py) · [测试](../../tools/test_link65_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-65` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/link65_report.py experiments/65 --output .local/check65
python -S -X utf8 -m unittest discover -s tools -p "test_link65*.py" -v
python -u -S -X utf8 tools/link65_runs.py .local/new65/runs
python -S -X utf8 tools/link65_report.py .local/new65 --output .local/new65/results
```

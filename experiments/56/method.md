# 56 · 引用掩码的行为边界

[结果](README.md) · [列表实现](Tracked56.java) · [木桶接入](Barrel56.java) · [查询接口](Proof56.java) · [测试入口](Probe56.java) · [列表访问](Access56.java) · [生成和采集](../../tools/mask56_runs.py) · [复算](../../tools/mask56_report.py) · [测试](../../tools/test_mask56_report.py)

## 原则

参考 [Lithium 1.21.1](https://github.com/CaffeineMC/lithium/blob/4fe343603cc0108a8125c5fbdfebe4124ea5988b/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/HopperBlockEntityMixin.java#L150-L275)跟踪库存变化以减少重复查询的做法。这里独立尝试更窄的判据，既不监听栈内部突变，也不缓存上次抽取结果。未运行或复用 Lithium 代码。

检查本机构建的 BarrelBlockEntity 和 NonNullList 字节码后，仅替换原版木桶在构造和 loadAdditional 中创建的 27 格固定列表。初值全部为 ItemStack.EMPTY，列表不暴露底层数组。第 i 位为 1 仅表示引用不是 EMPTY 单例。set 成功后同步按新引用更新，失败不改。clear 逐格写入，迭代器和子列表通过 set，增删仍受固定大小限制。读取直接访问木桶当前列表。替换为外部普通列表时返回 −1 并回退，不复制列表。装载 NBT 在新表上重建，旧表别名继续指向旧表。

保留[第 55 轮](../55/method.md)能力解析和严格类型检查。只把 Guard55 中的 isEmpty 替换为受跟踪且掩码为零的判断。探针在钩子实际提前返回时计数。没有待生成的战利品才可提前返回。受控单线程下，对非单例栈的原地操作永远无法清掉该位。代价是无法证明所有逻辑空桶。第三方修改列表实现、越过 set 写入、并发突变或观察被跳过的调用都超出范围。

## 对照

相同 NeoForge 21.1.228 独立服快照，锁定真实漏斗，在第 41 刻的 Pre 事件逐格重置木桶，用宿主钩子真实抽取。首次空桶检查来自构造，之后每格每操作前用同一份空 NBT 重建。包括新表恢复后写旧表、通过保留的外部引用写入、数量归零后原地增长、两格有货时的先后、空战利品表消费和失败写入。检查槽内容、实体库存、组件、转移数、战利品标志、全扫描引用掩码与增量值。基线只注入测试访问器，候选带计数复跑两次，另以无计数版本复查第 54 轮字节轨迹。每个操作的预期由 Python 独立建模。

清单记录[源码和环境](runs/manifest.json)。在 `experiment-56` 根目录执行，离线只需 Python 标准库。

```powershell
python -S -X utf8 tools/mask56_report.py experiments/56 --output .local/check56
python -S -X utf8 -m unittest discover -s tools -p "test_mask56*.py" -v
python -S -X utf8 tools/continuity.py --check
```

实测另需[第 48 轮环境](../48/method.md)，使用未占用的新目录。

```powershell
python -u -S -X utf8 tools/mask56_runs.py .local/new56/runs
python -S -X utf8 tools/mask56_report.py .local/new56 --output .local/new56/results
```

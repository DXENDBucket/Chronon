# 141 · 用一个进度位置描述一整组输出桶

[两个实服进程](sinks.csv) · [回调内七个存档](boundaries.csv) · [紧凑存档原件](boundary/0A141C.dat) · [逐刻记录](runs/manifest.json) · [完整汇总](summary.csv)

**1,024 个真实桶可以用两个整数表示当前的所有成品数量。** 当第 544 刻走到一半，有 512 个桶已装入第 67 件，其余桶仍为 66 件。此时读出一个可变栈，必须看见对应的精确状态。候选在这个位置退出共享表示，后续继续原来的逐项操作。每组完整交付 131,072 件。

## 成立的条件

只用于 Minecraft 1.21.1、NeoForge 21.1.228、JDK 21 的封闭独立服。沿用[135 的直接交付与循环移交](../135/README.md)。新建空桶，固定配方仅追加无额外组件的石头，固定顺序同步交付，从第零槽开始填满再换槽。没有战利品表、可重入监听、持有旧列表的外部代码、玩家、比较器与动态装卸。P 和 C 均保留实际 Before、Finished、标脏、补料和真实进料。只改变输出桶的状态与取值方式。

令 r 是已经完整交付的轮数，f 是本轮已成功的前缀长度。编号 i 的桶有 `r + int(i < f)` 件。第 j 槽有 `clamp(件数 − 64j, 0, 64)` 件。每次成功在原生 setItem 的位置推进 f。到达组尾归零并增加 r。**游标按实际成功次数变化**，时间本身不能制造物品。推进和保存都在服务端线程上完成，不能并发读到进位一半的 r 和 f。三处 Before、两处 Finished 额外校验当前及相邻桶的逐槽输出。

[实现](Sink141.java)内部为构造过程和编码私有保留 64 个样本栈。它们不会交给调用方。原生桶对象、底层 27 槽空数组、每个受跟踪列表的一个 int 和宿主绑定仍在。两个整数仅是同步组的**动态产量状态**。读取底层列表、替换库存或布局失效时，先按当前前缀展开全组，终止共享。条件不满足的世界不启用。研究实现中认证或操作断言失败立即中止，不在部分提交后重试。

## 如何验证可变引用与保存

[实服探针](Borrow141.java)在回调中调用真实 saveWithoutMetadata，最后一刻才把先前取得的复合标签写入压缩文件。[复算](../../tools/borrow141_report.py)逐槽解析，而非只看总数。

|操作|当前桶|尚未轮到的桶|
|---|---:|---:|
|第 528 刻首台刚交付|65|64|
|第 544 刻中间 Before|67|66|
|取出后半组首个桶的第 1 槽|67|66|
|该桶交付，新栈替换旧栈|67|下一台仍为 66|
|全程结束|128|128|

同一槽的旧引用从 2 被人为改到 4，新槽仍为 3。第 528 刻两个标签在最终输出时仍为 65 和 64。C 有 68,096 次紧凑提交，随后一次读取就展开了 1,024 个桶。这是值得单独推翻的代价。读取探针在封闭进程内执行，未验证任意模组绕过入口。两个进程包含额外观测和检查，且与其他非计时工作重叠，仅作为行为证据。

[Storage Drawers 的 1.21 接口](https://github.com/jaquadro/StorageDrawers/blob/1.21/common/src/main/java/com/jaquadro/minecraft/storagedrawers/api/storage/IDrawer.java)将物品原型与数量分开。[NeoForge IItemHandler](https://github.com/neoforged/NeoForge/blob/751c990308cb2002327d4dd473d029d47dd90528/src/main/java/net/neoforged/neoforge/items/IItemHandler.java)明确限制调用者改变读出的栈。这里增加了跨桶的同步表示，直接调用原生容器时按可变引用处理。未引入上游代码。Sol 提议检查跨栈、旧引用、旧快照和一次借用的全组代价。

## 复现

[采集](../../tools/borrow141_runs.py) · [篡改测试](../../tools/test_borrow141_report.py)。标签 `experiment-141`，重采沿用 [122 环境](../122/method.md)。两栈 1,033 刻各一次，先 C 后 P。

```powershell
python -S -X utf8 tools/borrow141_report.py experiments/141 --output .local/check141
python -S -X utf8 -m unittest discover -s tools -p "test_borrow141*.py"
python -S -X utf8 -u tools/borrow141_runs.py .local/new141/runs
python -S -X utf8 tools/borrow141_report.py .local/new141 --output .local/new141/results
```

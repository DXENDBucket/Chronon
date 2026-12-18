# 157 · 每类方块实体只问一次，能否写出同一份 NBT

[实服原始记录](runs/manifest.json) · [逐项核对](verification.csv) · [跨刻切片](observations.csv) · [保留的 NBT](boundary/0A157C.dat) · [实现](Packed157.java)

**可以，限同一时刻、同一目标区块内每一类只差坐标的生产线。** 在 1,024 条双栈线的真实独立服运行 1,033 刻，131,072 件成品。80 次实际区块序列化和 15 次额外取样共比较 24,320 个方块实体，3,293,019 字节的方块实体列表与原路径逐字节一致。这里额外做了重复编码、读回与改写，不能用于判断性能。

## 一份区块如何保存

- [154 C](../154/README.md) 的同步线已经让上桶、漏斗、压机、输出桶分别处于同一阶段。保留原来取得位置集合的顺序，在每次区块序列化时分别取这四类的一个完整原生样本。按宿主实际键顺序生成四段标准 NBT，复制并覆盖三个整数坐标。普通标签树的其余部分不变。全列表的字节在本次主线程保存调用内生成完毕，未延后模拟或更改提交、压缩、写入和确认。
- [列表入口](Section157.java)在同一位置交出一个 ListTag。写出时可直接传递已生成的正文。首次需要子节点时，[内部列表](Backing157.java)按原版解码，之后写回使用真实可变对象。每份保存都有独立字节数组，不持有世界引用。测试对另一个视图调用原生 copy，改动第一个坐标，复写必须改变，旧副本与参考值必须完全不变。15 个跨刻保留的列表在关服前一次写出，离线独立解析 3,840 个位置、槽、冷却、进度和守恒。
- 每个区块 64 条线。参考侧逐个导出，候选另取 4 个原生样本。因而 95 次共导出 6,175 个成品桶，其中 95 个是样本。计时组将去掉逐项参考，记录实际样本开销和生成的逻辑槽位两套计数。
- 同步循环内、未认证、非目标、数量不符时仍走原路径。此原型只在封闭实验布局上启用，依赖无外来组件、变更、异步写者或保存副作用的前提。几何检查无法证明这一点。若两台同阶段的物品有不同名字，或者桶有不同的附加数据，复制一个样本就可能覆盖另一个。不得对普通存档自动启用。模板不跨保存复用，额外内存由本批标准列表字节、四个样本以及必要时的完整读回承担。

[C2ME 的区块编码实现](https://github.com/RelativityMC/C2ME-fabric/blob/7f96288a00910f45cae80ca139ea1d9ee418a3ff/c2me-rewrites-chunk-serializer/src/main/java/com/ishland/c2me/rewrites/chunk_serializer/common/ChunkDataSerializer.java)（dev/1.21.3，7f96288）用 NbtWriter 写出固定列表，逐个消费已生成的方块实体复合标签。本轮再向前追到这些标签的生成点，按角色合并相同内容。没有引入其代码。

## 复现

Windows 11、Core Ultra 7 255H、Java 21、NeoForge 21.1.228、Minecraft 1.21.1，G1 1–3 GiB，沿用[快照与配置](../122/method.md)。[采集](../../tools/packed157_runs.py) · [复算](../../tools/packed157_report.py) · [损坏测试](../../tools/test_packed157_report.py)。

~~~powershell
python -S -X utf8 tools/packed157_report.py experiments/157 --output .local/check157
python -S -X utf8 -m unittest discover -s tools -p "test_packed157*.py"
python -S -X utf8 -u tools/packed157_runs.py .local/new157/runs
python -S -X utf8 tools/packed157_report.py .local/new157 --output .local/new157/results
~~~

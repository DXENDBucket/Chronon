# 176 · 同一份库存，为什么压缩字节不同

[逐区块对照](comparison.csv) · [后台拆分](costs.csv) · [逐笔时间与 SHA-256](records.csv) · [整服](charged.csv) · [固定输入重压](replay.csv) · [56 区块原始记录](56/frames/) · [64 区块原始记录](64/frames/)

**240 对区域记录全部不同，其中的 4,669,440 对方块实体按位置逐字节相同。** 在[174](../174/README.md)的两种退出路径上重采，保留写入 RegionFile.write 的完整缓冲，核对长度与 CRC32C。逐对解压，验证目标坐标、无重复位置、记录总数、类型、字段和列表外所有字节。只有 block_entities 的排列不同，每个区块有 304–730 项变动位置，共 144,396 项。相同坐标的原始复合标签连内部字段顺序都一致。首个样本第 1664 项分别来自 (0,89,0) 与 (0,27,2)，下标从零开始。

[157 的编码器](../157/Packed157.java)按 chunk.getBlockEntitiesPos() 的实际迭代顺序输出。解释到这一层已经足以说明压缩结果不同。无法追认没有保留原始内容的旧 174 样本，也无法仅凭本次数据确认顺序分歧发生在构造、容器散列还是其他环节。**只在诊断时按坐标配对。** 如果读取顺序影响重载后的先后关系，排序写回可能改变游戏。没有重排实际存档。

## 服务端究竟在算什么

沿用 174 的四个工作段、主机环境、观察点与全部确认。NeoForge 21.1.228，Minecraft 1.21.1，Java 21.0.9，Windows 11，G1 1–3 GiB，Core Ultra 7 255H。56 区块 PC、64 区块 CP 各一对。每次 1,033 刻，前 121 刻预热，880 刻正式，其余含收尾。分别 272,384 与 311,296 条双栈线。仍在 k1023 提前存全矩形并等回调，再于 k1024–1031 分八波写完矩形，末刻 1032 等全部回调。诊断探针额外保留每进程约 7.7–8.8 MB 区域帧，计时内有副本和探针成本。

|收尾八波，ms|进入存储至区域写入|DEFLATE 输出流 write 与 finish|扣除嵌套压缩后的 NBT 写出|
|---|---:|---:|---:|
|56 P|914|894|13|
|56 C|945|923|16|
|64 P|957|934|16|
|64 C|1031|1002|19|

时间为墙钟，包含线程被切走的时间。DeflaterOutputStream.write 本身还向内存缓冲输出。这里测到约 97%–98% 的准备时间在这条调用路径，不能等同于纯压缩 CPU。表格分开计算嵌套调用，未把 NBT 写出原值与压缩相加。四进程全程均值 9.18–10.13 ms，每进程超过 50 ms 共 25–41 刻。完整分布、CPU、分配与堆见[逐进程](charged.csv)，正式段与[积压](capacity.csv)、[卷与读页](os.csv)、[等待](waiting.csv)单列。每种规模一对，仅用于定位。

## 对完全相同的输入重新压缩

单独用 Python 标准库 zlib 1.3.1 重压 56 C 后八波的 133,915,093 B。先预热各臂一次，之后交错三组，按原始顺序收集成品，每次独立解压逐字节验证。压缩档位、线程数以外输入相同。同档不同线程输出摘要一致。

|等级|单线程中位数|四线程中位数|压缩流总量|含头部扇区|
|---|---:|---:|---:|---:|
|6|601 ms|168 ms|3,811,593 B|952|
|1|228 ms|64 ms|5,987,437 B|1493|

预先持有全部未压缩输入，计时不含解压校验、JVM 冻结、落盘及宿主调度。**这是独立回放**，不能将倍数套到整服。先试相同级别的有界并行，避免直接增加约 57% 输出量。借鉴 [C2ME 1.21.1](https://github.com/RelativityMC/C2ME-fabric/tree/ver/1.21.1) 的多核区块 I/O 思路，结合仓库[第 23 轮](../23/README.md)的负例。未复用外部代码。

## 复现

仅需 Python 即可复算归档。重采按[174](../174/README.md)准备 Windows 环境。文件中每帧先写大端请求号和五个 long，随后是原始区域记录，含四字节长度和编码类型。独立回放的 Python、zlib、压缩结果、CPU 和时间记录见[清单](replay.json)。

~~~powershell
python -S -X utf8 tools/record176_report.py experiments/176 --output .local/check176
python -S -X utf8 -m unittest discover -s tools -p "test_record176*.py"
python -S -X utf8 -u tools/record176_runs.py .local/new176
python -S -X utf8 tools/record176_replay.py .local/new176 .local/new176/replay.json
python -S -X utf8 tools/record176_report.py .local/new176 --output .local/new176/results
~~~

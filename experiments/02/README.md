# 02 · Java 与 Rust 双后端能否共用同一条查询路径？

[架构和数据布局](../../docs/architecture.md) · [首轮对照](../01/docs/round-01.md) · [宿主数据](results/host/) · [独立回放](results/kernel/)

**可行。保留 Rust 为可选实验后端，继续用 Java 作默认对照。** 本机 1,024 个固定传感器的独立批次平均节省 0.91–3.25 μs，端到端的服务端测试没有显示稳定收益。只迁移这一步不足以支持默认启用原生库。

## 独立回放

单位为 μs。total 包含打包变化、执行算法、读回标记和顺序校验。每个场景每种模式共 720 个稳定样本。

| 场景 | Java total 均值 | Rust total 均值 | Java → Rust P99 | 三个 JVM 中 Rust 平均更快 |
|---|---:|---:|---:|---:|
| 均匀低移动 | 8.11 | 4.85 | 31.5 → 19.8 | 3/3 |
| 均匀高移动 | 7.07 | 6.00 | 8.7 → 7.3 | 3/3 |
| 拥挤低移动 | 10.24 | 7.61 | 18.9 → 13.6 | 3/3 |
| 拥挤高移动 | 7.13 | 6.22 | 18.9 → 17.3 | 2/3 |
| 均匀低移动，64 次查询 | 0.74 | 0.43 | 1.4 → 1.2 | 3/3 |
| 均匀低移动，4,096 次查询 | 35.15 | 21.36 | 105.3 → 68.6 | 3/3 |

相同 DirectByteBuffer 布局下，Rust 在大批次里有可测量的优势。这个比较没有覆盖 Java 堆数组的最优实现，不能推广为语言本身的差距。64 次查询耗时与该环境约 0.1 μs 的时钟步进接近，且 Java 第二个进程均值受慢帧影响。参见[分段、分进程与分位数](results/kernel/summary.csv)。

## NeoForge 独立服务端

单位为 μs，完整 tickServer 边界，每种模式每场景 3×240 个稳定刻。下表第一列耗时为本轮重新运行的首轮算法，保留其原本的版本戳机制。最后一列是各次配对中 Rust 相对 Java 批处理的整刻均值变化。

| 场景 | index 均值 | Java 均值 | Rust 均值 | Java → Rust P99 | 三组均值变化 |
|---|---:|---:|---:|---:|---|
| 均匀低移动 | 745 | 709 | 882 | 1,742 → 2,344 | +36.7%、+6.6%、+30.7% |
| 均匀高移动 | 1,621 | 1,322 | 2,156 | 2,631 → 7,108 | +160.7%、+26.5%、+19.9% |
| 拥挤低移动 | 4,520 | 4,064 | 4,918 | 10,581 → 9,318 | +21.4%、+31.2%、+11.3% |
| 拥挤高移动 | 5,540 | 5,314 | 5,075 | 12,247 → 9,511 | +5.4%、+8.6%、−25.7% |

前三种负载在这三次配对中均为 Rust 组整刻更慢，最后一组方向不稳。服务端进程之间的波动远大于内核收益，不能把整刻差值全部归因于 JNI。以均匀低移动为例，移动和应用失效合计均值为 Java 20.0、Rust 20.7 μs，整刻却差约 174 μs。宿主的共同路径也在变化。所有样本保留，详见[完整汇总](results/host/summary.csv)、[逐进程数据](results/host/runs.csv)和[配对差值](results/host/paired.csv)。

一次超 50 ms 样本出现在 [1-rust](results/host/1-rust.csv.gz) 的 spread_high 第 27 号稳定刻。整刻 53.018 ms，移动与本轮失效判断合计 0.167 ms，后续脚本查询批次 44.670 ms。尖峰主要发生在失效批次之外，原始计数无法区分 GC、系统调度和其他停顿。其余场景和模式没有超 50 ms 样本。下次用同一 JVM 分块切换实现并单列诊断采样，先缩小这一噪声来源。

## 验证

- Rust 安全核心的单元测试通过。Java 和带 `-Xcheck:jni` 的 Rust 各用独立矩形相交对照检查 257,000 个槽，均命中 86,569 个，零差异。另测负坐标、第 31 位、空帧、无写入重置、越界、跨线程和状态错误。
- 原 Java 索引通过 320,000 次独立检查，宿主原索引通过 9 项生命周期检查。这些生命周期测试不代表新批处理已覆盖任意动态写入。
- 9 次启动每次 965 行，包含 5 个首刻。按首轮相同阶段逐刻检查移动数、跨区段数、复用数、谓词调用量、返回量和有序指纹，全部匹配。独立回放另核对 3×1,440 对结果的有序标记指纹，其中对应服务端的四个场景核对了每刻移动和失效总数。
- 单批常驻缓冲区 8 KiB，另有 32 行掩码及 Java 对象。Java 堆分配不涵盖全部原生内存。每批同步完成，基于原查询的缓存回退仍由 Java 执行。

## 比较范围

本轮只更换缓存失效判断。其余计算沿用首轮，包括宿主空间查询、原顺序谓词、缓存命中时的 AABB 复查和结果消费。每刻 384 个盔甲架，1,024 次固定范围查询。实体半宽 0.25，水平查询半径 1，固定 4 格的失效粒度。均匀和拥挤区域边长分别为 60 和 12，低、高移动期望比例为 1% 和 75%，移动为重新取点的瞬移。

| 模式 | 变化 |
|---|---|
| index | 首轮 Java 版本戳作为迁移对照 |
| java | Java 批量构造 32 行位掩码，并逐个输出失效标记 |
| rust | 使用同一缓冲区和位掩码算法，每批一次 JNI 调用，失效标记仍在 Java 侧应用 |

独立回放只模拟发生变化的位置以及固定查询的水平投影，不生成 Minecraft 对象。Java 和 Rust 逐帧交替先后顺序，每个 JVM 先用两种负载分别预热 4,000 帧。每场景从同一种子开始，再预热 160 帧，测 240 帧。三个 JVM 共 720 对样本。flush 包括选定后端的调用以及 JNI 边界，total 从打包旧新范围开始，到按顺序读取并混合所有标记结束。固定传感器在构造时写入一次。输入生成、对象构造和 CSV 输出不计入批次。计时器开销包含在实测中，微小差异不作定论。这套回放没有 JMH 隔离，也没有单独测纯 Rust 算术。

宿主从首轮快照分别启动 9 次，顺序为 index / java / rust，rust / index / java，java / rust / index。每次独立启动先全局预热 600 刻。其余场景预热与回放一致。服务端使用 tick sprint，计时覆盖 tickServer，包含同步写入、调用、验证和原始模拟，不含主动等待。失效和应用标记计入 move_batch_ns。原始数据含首刻，稳定统计排除预热和首刻。paired.csv 的差值以 java 为基线。未加载额外内容模组。该计划没有复测 20 TPS 容量，也不适合外推自然存档。

## 从根目录重放

已归档数据可用 `python tools/verify.py` 复核。重跑使用 JDK 21、Rust MSVC、Python 3.13 和同版 NeoForge 安装。启动前按[根目录说明](../../README.md)设置 JAVA_HOME、JDK21 和 Path。宿主要求已有 EULA 接受配置，运行器只读原安装，在 .local 下重建测试实例。不使用用户存档。下列命令使用新输出目录，请勿并行运行多个宿主任务。

```powershell
$env:CHRONON_HOST = (Resolve-Path ../ServerTest).Path
if (!(Test-Path .local/snapshot)) {
    Expand-Archive experiments/01/results/snapshot.zip .local/snapshot
}
python tools/lab.py
.\gradlew.bat nativeCheck
.\gradlew.bat :chronon-neoforge:labJar
python tools/host.py
python tools/experiment.py experiments/02/host.csv .local/replay-host
python tools/analyze.py .local/replay-host
.\gradlew.bat :chronon-benchmarks:compare
python tools/replay.py .local/replay-host .local/replay-kernel --capture .local/kernel
```

首次记录的输出目录分别是 experiments/02/results/host 和 experiments/02/results/kernel。完整的启动参数、依赖、代码哈希和硬件见 [environment.json](results/host/environment.json)。Rust 动态库保存在本地 target/release 中，不随研究数据分发。独立回放固定堆 256 MiB、G1，使用相同的 JDK 和 release 动态库。

首轮的 src、tests、scripts、plans 和结果整体保存在 experiments/01 以便校验。若在归档目录内运行旧命令，先将 CHRONON_HOST 设置为原安装绝对路径，旧运行器的默认相对路径不再指向本机原安装。

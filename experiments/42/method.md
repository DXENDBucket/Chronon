# 实验 42　方法与复现

[报告](README.md) · [运行清单](runs/manifest.json) · [复测清单](repeat/manifest.json) · [逐窗](windows.csv) · [逐进程配对](pairs.csv)

## 命令

基线 `eaec909`，归档 `experiment-42`。从根目录离线复算只需 Python 标准库和仓库内数据。

```powershell
python -S tools/confirmed_report.py experiments/42 --output .local/recheck42
python -S -m unittest discover -s tools -p test_confirmed_report.py
python -S tools/continuity.py --check
```

重新实测需要[本地环境](../../README.md)的 JDK 21 和 .local/libraries，配置须与[实验 36](../36/runs/manifest.json)的依赖和运行时相符。用新的输出目录。只在 .local 的临时目录回放区域文件，不启动服务端，不访问玩家世界。

```powershell
python -S tools/confirmed_runs.py .local/new42/runs
python -S tools/confirmed_repeat.py .local/new42
python -S tools/confirmed_report.py .local/new42 --output .local/new42/results
```

Windows 11 26300，Core Ultra 7 255H，16 个逻辑处理器，约 15.4 GiB 可见内存。HotSpot 21.0.9，G1，512–1536 MiB。沿用[实验 25 的已有工作记录](../25/method.md)对 C2ME 0.3.5.0 的分配和 Moonrise v1.2.1 的 NBT 与同步设置的对照。未运行或移植这些模组。使用本机 Minecraft 1.21.1、NeoForge 21.1.228 的类和库，沿用[第 36 轮](../36/method.md)的独立 RegionFile 路线，增加基于上次确认内容的复用、时间戳分组和故障检查。

## 固定输入

[运行器](../../tools/confirmed_runs.py)核对[第 41 轮原始记录](../41/runs/manifest.json)，从 0、3、4 号进程的 writes.csv、ticks.csv 和 records.gz 提取六种模式。依提交顺序保存槽号、完整 NBT、压缩记录，各整数为大端 32 位，两个字节数组均以长度开头。每个来源有 1,560 份记录。按组编号重排窗口，保留同一窗口内的实际提交顺序。每窗拷贝[第 19 轮快照](../19/snapshot.zip)的 world/entities/r.6.6.mca，先完整写入 20 份预备版本并刷新，再计 12 批，每批 20 份，每批间隔 50 ms。没有重用上一个窗口的文件、缓存或预知后续变化。

| mode | 每批变化的区块数 | 正式批次的同步 |
|---|---|---|
| 0、1、2 | 0、1、20 | 步骤内仍是 DSYNC 写，12 批结束统一 flush |
| 3、4、5 | 0、1、20 | 每批结束 flush |

[回放器](Replay42.java)启动时把每份 NBT 读为 CompoundTag，预检重新编码字节完全一致。计时覆盖每次 NbtIo.write 及整个区域写入，未计从活动实体构造标签、传入队列、事件派发、其他维度和元数据。单写者按顺序处理批内的全部工作，没有复制原线程调度或并发生产者，非刷新场景也计入该批全部文件服务时间。只扣除主动限速的等待。超过 50 ms 时下一批按原定发出时间计算迟到量，不丢工作。未测持续容量。

每个 JVM 先跑 4 个无节拍限制的预热窗，每条路径一次。正式阶段用 6 组 × 4 条路径，12 个 JVM 共 288 窗、3,456 批、69,120 次目标提交。每个来源各有 4 个 JVM，同一负载的四条路径各出现在每个位置一次，12 种有向相邻顺序均出现一次。[异常复测](../../tools/confirmed_repeat.py)单独使用主实验进程 2 的输入和预热顺序，固定 mode 2，4 个新 JVM 各 6 组，路径轮换。首个补测进程首组使用原异常顺序。

## 状态和写入契约

[Store42](Store42.java)持有区域文件，使用当前版本的 DEFLATE、DSYNC、扇区分配和清理逻辑。只支持该快照的内联单扇区记录。用本机 javap 核对 RegionFile.write、getTimestamp、writeHeader 和 ChunkBuffer.close，反射读取区域头部的共享缓冲区并安装[文件计数器](Channel42.java)。每条路径都经过同一计数器，短写即报错。反射和版本相关行为只用于隔离实验。

| arm | 命中时 | 未命中时 |
|---:|---|---|
| 0 原路径 | 无缓存 | NbtIo.write 直接写入宿主压缩流 |
| 1 复用压缩 | 使用确认过的完整 DEFLATE 记录，调用宿主 write 重新分配并写数据和文件头 | 写出完整 NBT 到私有数组，压缩、提交，保留两份字节 |
| 2 保留位置 | 原区域槽位不变，按当前秒重写整个头部 | 与 1 相同，仅保留未压缩字节 |
| 3 按时间戳写头 | 与 2 相同，若时间戳也未变则省去写头 | 与 2 相同 |

- 候选逐次序列化，用完整数组相等与已确认位置共同判定。每文件独立 1,024 槽，单槽只留上次成功内容。修改、清空、失效和关闭时移除旧状态。同步方法排斥同时提交，拒绝重入。命中时保留区域写入的 JFR 通知。保留位置时仍逐次尝试删除对应的外部 .mcc。即使头部相同也保留清理和指定的文件同步。
- “确认”表示同步写入和清理调用成功返回。任何提交、清空、强制同步失败都会清空缓存并拒绝继续写入，关闭后重开核对可见内容，禁止假定失败前没有发布。原型在独占文件前提下工作，不能发现未通知的外部覆盖、同位置损坏或第三方回调。没有断电保证。时间戳用执行时秒值，不回放旧墙钟。
- [独立检查](Guard42.java)遍历三份输入、六种负载和四条路径，包括预备批，18,720 次提交逐笔核对文件头其他字节、时间戳范围、压缩内容与位置。另测等长变化、创建、清空、从一槽移到另一槽、主动失效、重开、跨秒、外部文件清理成功与失败、同槽写入时另一提交等待。三个候选各注入数据和头部写入前后失败、两种短写和强制同步失败。故障注入验证指定副本上的可见性和重开，未模拟设备掉电或实体管理器的真实迁移。
- 实测每窗关闭文件后另读最终 20 个槽，检查压缩内容及时间范围。这个验证不在工作计时内。只将全部成功的运行写入清单。窗口内没有跳过命中检查、缓存建设、清理或同步开销。

## 统计

[批次原始表](runs/0/batches.csv)时间为纳秒，lo、hi 是夹住批次的 epoch 秒。window 负值为预热，row 0 为每窗预备写。work 是单写者实际经过时间。late 为开工相对计划时间的延迟。over50 统计工作本身超过预算，late50 计入迟到。cpu 和 alloc 是当前线程增量，CPU 时钟量化较粗，heap 为 JVM 堆占用采样。retained、peak 只计缓存内容，不含对象及索引。bytes 为 FileChannel 请求量，不代表硬件流量。other_ms 是批耗时减去数据、头部及强制同步调用，仍含编码、复制、分配、元数据和调度成本。

[窗口原始表](runs/0/windows.csv)记录打开、末尾额外同步、关闭、校验和 GC。[窗口汇总](windows.csv)的 total_ms 加入开关文件、冷缓存预备写和末尾同步，排除主动限速、复原测试文件、离线读回及记录格式化。[效果](effects.csv)按同进程同负载的基准减候选，分配增量方向相反。按进程逐个剔除看均值波动，分位数用上整秩。[跨秒表](seconds.csv)按 arm 3 是否有重复记录需要写头分组，advance 1 表示至少一次。[复测](repeat.csv)的 fork −1 表示合并四个新进程。

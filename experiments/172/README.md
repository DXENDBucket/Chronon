# 172 · 玩家进服后，能只暂停一条线吗

[启动工坊](../../chronon-loader/live/README.md) · [服务端事件](events.csv) · [两份盘面](worlds.csv) · [逐线读数](reads.csv) · [原始记录](runs/manifest.json)

**可以，在原生配方的范围内。** 没有安装客户端模组。一个真实 1.21.1 客户端进入独立服务端，执行 /chronon demo，操作拉杆，打开木桶并退出。311,296 条双栈线中，0 号的逻辑年龄两次都是 49，相邻线从 72 走到 87。再选 155648 号，停服时有两个不同步的状态。新 JVM 恢复公共时钟 302、例外 262 和 229、累计 11,206,642 件。重启后拉杆仍然有效，155648 号保持 229，相邻线从 303 走到 320。解除后前者继续至 260。

## 两套明确的行为

- **实体工坊**由独立编译的 press、breaker、panel 三个 JAR 提供节拍、红石否决和结果监听。文件顺序刻意相反，按显式依赖装配。在 tickServer 返回前依次处理 A、B，沿用原版木桶的写入及通知。玩家拨动 A，控制台布置输入 4 块圆石，游戏时间 528、536、544 连续取消，首件在 552 交付，比较器在 554 变为 1。打开输出桶时加装真实漏斗，再送 3 块，确认开着时第 7 件到达。冷启动后继续到 8，另外 3 块泥土原样保留。B 全程否决，桶内 16 块不动。比对了两次正常停服的实际区块、比较器、漏斗和桶。客户端点击由隔离 Windows 桌面自动化驱动，传送、给料、切换编号及冷启动解除联锁由控制台驱动。没有模拟玩家网络包来替代客户端。
- **原生配方**仅允许统一输入、固定转移、指定线暂停和只读投影。第 0 刻拉取，8 刻推送，16 刻首件，每 512 刻补一栈，最后两件仍按原相位交付。每条线的五个数量由已接受刻数唯一确定。公共时钟加有序例外表足以回答逐线库存和累计产量。设 e 为例外数，每刻遍历及快照 O(1+e)，单线定位和新增 O(log(2+e))。每次提交到原版 command storage 的状态数组为 24+8e 字节，另有 NBT 包装、上批总量与内存对象。e 可以增长至整批规模。切换选择不会抹去之前落后的线。每刻同步完成状态变更，磁盘写入沿用宿主节奏。
- 两者共享真实控制信号，**物品账本独立**。没有把 311,296 份虚拟物品兑进真实木桶，没有逐台 NeoForge 事件。任意第三方写入、取消回调或拿走 ItemStack 的情况不满足原生前提。投影读数也不证明未知模组安全。当前仅验证正常保存和冷启动，未验证崩溃原子性、跨版本迁移和任意地图。一次交互测试只说明功能。

[独立测试](../../chronon-loader/live/tests/FleetTest.java)逐步运行小规模模拟，检查切换、边界、恢复及坏数据。结合 [Lithium 的漏斗说明](https://github.com/CaffeineMC/lithium/blob/4fe343603cc0108a8125c5fbdfebe4124ea5988b/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/README.md)对容器缓存与比较器的约束，本轮保留动态机器的真实读写。共享值借鉴 [DuckDB 1.5 常量向量](https://duckdb.org/docs/1.5/internals/vector)的表示思想，此处需额外处理独立时钟、归并、恢复。未复制两者代码。

## 复核

同[166](../166/README.md)机器，Windows 11、Java 21.0.9、G1 1–3 GiB，换成独立原版服务端。清单保存 JVM、源码和构建输入摘要。客户端实验使用本地正版文件、隔离离线测试身份，截图只留本机。下列前两行无需游戏。重采时 mc 指向本机游戏目录，jar 指向原版客户端 JAR，version 指向[对应官方版本清单](https://piston-meta.mojang.com/v1/packages/467f556e32880aa59b8eb2d209e83d96202cf94a/1.21.1.json)。时钟起点由实际客户端加载决定，核对相对顺序与守恒。

~~~powershell
python -S -X utf8 tools/play172_report.py experiments/172 --output .local/check172
python -S -X utf8 -m unittest discover -s tools -p "test_play172*.py"
python -S -X utf8 -u tools/play172_runs.py .local/new172/runs "$mc" "$jar" "$version" --images .local/new172/screens
python -S -X utf8 tools/play172_report.py .local/new172 --output .local/new172/results
~~~

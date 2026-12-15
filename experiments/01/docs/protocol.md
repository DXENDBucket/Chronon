# 01 · 固定观测区域的重复实体查询

## 如何重放

本轮在 Windows 的 PowerShell 下使用 Python 3.13 标准库、JDK 21 和已安装且已同意 EULA 的 NeoForge 21.1.228 独立服务端。编译直接使用该安装中的服务端类、NeoForge、Mixin 和依赖。安装目录只读，实验不复制原存档、模组、玩家或权限数据。没有自动同意 EULA 的步骤。不要把实验 jar 放到游玩实例。

若默认路径不适用，可先在仓库根目录设置环境变量。默认宿主是同级的 ServerTest，JDK 在下例位置。

```powershell
$env:CHRONON_HOST = (Resolve-Path ../ServerTest).Path
$env:JDK21 = 'C:\Program Files\Java\jdk-21'
$env:Path = "$env:JDK21\bin;$env:Path"
```

新工作区先解压随附快照。已有本轮 `.local/snapshot` 时跳过。若想从种子独立生成世界，在另一个干净工作区跳过解压，直接执行 `python scripts/lab.py`。重新生成的时间戳和区块文件哈希可能不同。

```powershell
Expand-Archive -LiteralPath results/snapshot.zip -DestinationPath .local/snapshot
python scripts/lab.py
python -c "import sys,json;sys.path.insert(0,'scripts');from lab import *;m=json.loads(Path('results/latency/environment.json').read_text());assert manifest(SNAP)==m['snapshot'];assert manifest(LIB)==m['libraries']"
```

下面的命令共用一个临时实例，依次执行。每次启动前重置 `.local/instance`，脚本会检查标记文件。请保留测量目录，每次复测换一个新目录。默认只监听回环地址，端口由系统分配。

```powershell
javac -d .local/unit src/chronon/core/Sensors.java tests/SensorTest.java
java -cp .local/unit SensorTest
python tests/host.py
python scripts/run.py base observe index
python scripts/experiment.py plans/latency.csv results/replay-latency
python scripts/analyze.py results/replay-latency
python scripts/experiment.py plans/capacity.csv results/replay-capacity --paced --orders "base,index index,base base,index"
python scripts/analyze.py results/replay-capacity
python scripts/experiment.py plans/spike.csv results/replay-spike --orders base
python scripts/analyze.py results/replay-spike
```

尖峰复现把原计划中第 6,000 刻前的负载替换成单个盔甲架，保持同样的采样偏移。默认 debug.log 没有输出自动保存标记。另用 `python tests/confirm_save.py` 单独计时 saveEverything，输出 `.local/save.log` 和 `.local/save.csv.gz`。首次记录时的目录分别为 `results/latency`、`results/capacity`、`results/spike`。最后执行 `python scripts/spike.py results .local/save.log` 并将诊断数据另存为 `results/save-probe.csv.gz`。这次诊断带额外探针和日志输出，未并入正式测量。

也可离线校验、分析已有原始数据并重建图表。以下命令不需要宿主安装。

```powershell
python tests/evidence.py
python scripts/analyze.py results/latency results/capacity results/spike
python scripts/spike.py results
python scripts/chart.py results
```

## 假设和对照

在同一宿主、同一快照中，反复查询固定区域。如果邻近实体不变，则可以复用有序的几何相交列表。每次查询仍执行原谓词，它的通过条件随刻数变化。对比三种模式。

| 模式 | 执行内容 |
|---|---|
| base | 最小共用夹具。进入与离开 MinecraftServer.tickServer 的计时、输入和结果校验、主循环任务计数。查询由原 Level.getEntities 执行。 |
| observe | 在 base 上加无类型 Level.getEntities、EntitySection 和实体移动回调的探针。只用这一组判断该路径的占比。 |
| index | 与 base 使用同一个 jar。用 JVM 参数 `-Dchronon.enabled=true` 打开脚本查询缓存。宿主自发查询全部保持原路径。没有 observe 探针。 |

base 仍有输入驱动和外层计时，不能用它估计所有测量代码相对裸服的成本。observe 对 base 的差值只估计新增探针开销。不开 `-Dchronon.lab=true` 不启动夹具。夹具只用于隔离服务端，运行完会停止该进程。

## 固定输入和时间边界

- 游戏版本为 1.21.1，使用无结构超平坦世界，种子 1002026，强加载 X/Z 各 0 至 3 的 16 个区块，视距和模拟距离均为 6。无玩家，和平，关闭生物生成、随机刻、天气与昼夜变化。所有组规则相同。实体仍逐刻完整执行，场景结束时逐一断言 tickCount。没有模拟生存基地、网络、第三方模组或区块生成。
- 每轮启动从同一份保存好的快照复制世界。第 60 刻起依次执行计划。不同场景共用这次 JVM，移除旧场景实体，重新构造实体与查询，计划顺序固定。各组比较同一计划位置。
- 计划每行依次给出场景名、实体数、脚本查询数、是否拥挤、每千实体的期望移动数、预热刻数、采样刻数。每个阶段重新设置 java.util.Random，实体使用种子 100，查询使用 42。无重力盔甲架在 y=10。X/Z 位置独立均匀落在边长 60 或 12 的正方形，中心均为 (32,32)。移动是重新抽取平面位置的瞬移，不能外推成自然步行。
- 每刻先用固定输入移动，再以固定顺序查全部传感器，之后继续执行宿主 Tick。传感器为 2×4×2 AABB，水平半径 1，纵向范围 [9,13]。脚本查询显式使用空排除实体和纯谓词。指纹逐项混合查询边界、进入谓词的 UUID 低位、结果大小和返回对象的 UUID 低位。UUID 低位在场景内唯一。每刻返回顺序参与校验。指纹比对有散列碰撞的理论风险，生命周期测试另做直接列表比对。
- 延迟组在第一个预热阶段开启宿主 tick sprint，控制主循环主动休眠和升频影响。容量组保持正常 20 TPS。两者都只计 tickServer 内的墙钟时间，含本刻移动、查询、原模拟、同步等待和运行时停顿。外层准备、写行、主动等待、刻间工作未计入。完整 Tick 指该方法边界。外围线程的所有成本无法由该数字覆盖。两种调度方式分开报告。
- 每阶段首刻单独记录，负数 t 表示此刻。setup_ns 与 setup_B 记录构造夹具和生成实体，首刻 wall_ns 包含冷查询。预热其余刻不进入统计。计划不涵盖持续生成区块，首次建图由无模组的隔离实例在计时前完成。

## 宿主与候选

本机安装的 NeoForge server 补丁 jar 优先，其次读取 1.21.1-20240808.144430 的 srg jar。可用下列命令复查。

```powershell
$cp = '.local/libraries/net/neoforged/neoforge/21.1.228/neoforge-21.1.228-server.jar;.local/libraries/net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar'
javap -c -p -classpath $cp net.minecraft.world.level.entity.EntitySectionStorage net.minecraft.world.level.entity.EntitySection net.minecraft.world.level.Level 'net.minecraft.world.level.entity.PersistentEntitySectionManager$Callback'
```

该版本用 LongAVLTreeSet 排序区段键，Long2ObjectOpenHashMap 访问区段。每区段为 16³ 方块。查询先把范围沿 X/Z 两端各扩 2，Y 下界扩 4，按 X 取有序键子集，筛掉范围外、空或不可见区段，再按区段内集合顺序检查碰撞箱。无类型查询通过排除对象、谓词以及 NeoForge 的多部件追加逻辑得到结果。移动回调在区段键变化时移出和重加。

`Sensors<T>` 只依赖 JDK。用 32×32 个长整数记录 4×4 水平格的最近写入版本。每个查询槽保存格子范围、记录版本和宿主给出的有序相交对象。变更同步标记旧、新包围盒覆盖的所有格，包含边缘，忽略 Y 只会增加失效。命中重检 AABB、调用当刻谓词、构造返回列表。失效时原查询边执行原谓词边记录进入谓词的对象，完成后发布。没有异步提交，没有跨线程同步或把欠下的工作移到下一刻。

版本数组的元素占 8192 字节，另加数组头、每个槽、列表及其后备数组。总空间随查询数及各槽历史峰值容量增长。旧引用可能保留到下次刷新或场景销毁。按压缩指针每引用 4 字节估算，1024 个槽平均各 15 个对象时仅有效引用约 60 KiB。详情见实测分配和堆占用，二者都不能直接等价于索引常驻空间。

候选只接受本夹具已知的静止实体与同步移动，以及不改变世界的谓词。位置超出 [-32,96)、任意实体变更未通知、可见性变化、复杂实体部件、带副作用的谓词或跨线程访问均不在其使用范围。一般游戏查询没有接入该缓存，仍走宿主。夹具通过受控写入标记变更，验证程序另显式通知生成、移除和尺寸变化。未来若扩大范围，必须先覆盖所有写入和查询期间重入，不能假定一次 onMove 能覆盖尺寸变更。停用开关或丢弃整个派生索引即可恢复原查询。

## 数据说明

每套结果的 environment.json 留下 JVM、处理器、系统、参数、脚本及源码 SHA-256、依赖清单、世界逐文件哈希与运行顺序。初始目录为空，无已有 Git 提交。源码身份以实际运行时的哈希为准。每个压缩 CSV 是一次独立 JVM 的采样。分析脚本在配对输入、行为指纹、预期样本、宿主调用或迁移计数不符时退出。

| 字段 | 含义 |
|---|---|
| wall_ns、cpu_ns、alloc_B、heap_B | Tick 墙钟、服务器主线程 CPU、该线程分配、进程 Java 堆已用量快照。Windows 的线程 CPU 计数在此环境按 15.625 ms 跳变，只看大样本均值。 |
| queue_in、queue_out、done | 主服务端 BlockableEventLoop 入口与出口队列长度、与上一行对应刻结束之间完成的 TickTask 数。含刻间完成量，无法代表区块 I/O 或所有工作池。 |
| moved、crossed、reused | 发生瞬移、跨 16 格区段的实体数，复用成功的脚本查询数。 |
| tested、returned、hash | 脚本谓词调用量、通过量和有序指纹。 |
| move_batch_ns、query_batch_ns | 脚本整批移动含随机输入与失效，整批查询含回退、校验及输出消费。 |
| calls、candidates、intersections、hits | 仅 observe 有效。无类型 Level 查询次数、区段内 AABB 检查数、相交次数和返回数。包括宿主自发查询。 |
| adds、callbacks、callback_ns、level_ns | 仅 observe 有效。区段插入次数、移动回调次数、其总耗时和 Level 查询总耗时。探针只适用于本场景单线程无嵌套调用，计时有重叠，不相加。 |

summary.csv 汇总稳定样本，runs.csv 按进程汇总，first.csv 单列首刻，paired.csv 的差值方向是当前模式减 base。分位数按最近秩计算。容量以每 20 刻为一窗，连续三个完整窗口平均耗时均超过 50 ms 视作持续超预算。另以 `max(0, 上一刻积压 + 本刻耗时 - 50 ms)` 估计最少未消化的时间。这个模型不包含重置追赶时钟或外围工作，实际任务队列另查 queue 字段。

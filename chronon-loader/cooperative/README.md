# Chronon Loader Demo 11 · 双人工坊

两名玩家可在同一个生存世界里分工，西厂投料、改配方，东厂过滤、提货和检查断路。保留 [Demo 10 的双仓、供电、扩建和再生原料](../factory/README.md)。工坊仍用 11 个独立编译的 API 10 模组，新增的机器和区块诊断放在服务端适配层。

## 建立新工坊

从仓库根目录构建，需要已接受 EULA 的本机测试宿主、Minecraft Java 1.21.1 服务端与映射、JDK 21 和 Python 3.11 以上。选择尚不存在的新目录。不要与其他版本混装，也不要导入玩家世界。

~~~powershell
python -S -X utf8 tools/loader_cooperative.py .local/chronon-cooperative
python -S -X utf8 .local/chronon-cooperative/live.py --prepare
python -S -X utf8 .local/chronon-cooperative/live.py --status
python -S -X utf8 .local/chronon-cooperative/live.py
~~~

以后可双击安装目录的 `Start Chronon.cmd`。看到 `LIVE ready` 后，两个本机客户端用不同的离线名字直连 `127.0.0.1:25582`。可在原版客户端输入命令，或用 [Demo 11 客户端](../client11/README.md) 的工坊面板。此服只监听本机，所有玩家共享配置权限与物品，不要对外转发。

## 第一次协作

1. 西厂玩家在物资桶 (4, −60, 7) 取四块圆石与四份煤，输入下面第一行，将成品分流到 0 和 4 号仓。把两种原料放进 (6, −60, 4) 的西桶。保留 1 号金块上的红石锁。
2. 东厂玩家先用第二行查看 0 号。两仓各有两件时执行第三行，把四块石砖提到 (24, −60, 7) 的东桶。最后一行查询 4 号的上次结算和最近一次完整区块观察。若用的是聊天框，每次一行。

~~~text
/chronon split 0 0 4 7 8
/chronon dispatch 0
/chronon collect 4 0 4 7 stone
/chronon inspect 4 1
~~~

切换配方可用 `/chronon recipe 0 slate`，同时将第三行最后一词改为 `slate`，给西桶放深板岩圆石和燃料。断开铜路仍可用本地仓。想验证远端断路，可按 [第三个区块](../factory/README.md#扩到第三个区块) 搭建 5 号，改为向 0、5 号分流。在另一端用 `/chronon route 4 5` 使 4 号服务 5 号线，拆掉通往 5 号的铜块，等一波再检查。补回后可用 `/chronon route 4 4` 恢复本线。

## 读懂诊断

命令 `/chronon inspect P R` 查询端口 P（0 至 1023）。R 是 1 至 2147483647 的客户端请求号。以下为一次完整回执。

~~~text
[Chronon] inspect=0 req=1 rev=1 tick=18 wave=16 line=0 state=OPEN in=0 out=0 chunk=0,0 seen=17 loaded=1 sim=0 spawn=0 sync=0 stage=IDLE ns=13989100
~~~

| 字段 | 时间和含义 |
|---|---|
| req / rev | 原样回显请求号。每次查询分配一个递增的快照号，全服共享，进程重启归零。允许重复、错序读取，每次都可能读到新结果。写命令不自动重试 |
| tick / loaded | 收到命令时的世界时间与金块中心区块是否可读。查询不申请加载。边界木桶可能在另一块。原版 `execute if loaded` 还要求实体刻状态及实体已加载 |
| line / wave | 现在服务的生产线号与最近一次匹配端口配置的结算刻。每八刻先加工后逐口转移，新绑定要等第一波。配方、红石等在波间改变时，历史诊断仍反映上一次结算 |
| stage | 加工阶段在物流前的结果。WORK 有工序推进，IDLE 无待加工任务，FULL 成品占满 16 件，PAUSE 配方暂停，FILTER 原料不匹配，ENERGY 电力不足，OFFLINE 有待加工原料但生产线不可用。发电单独结算 |
| state | 本口物流许可。OPEN 可尝试，POWER 红石锁，CHUNK 结构附近区块未加载，CORE 缺金块，BARREL 桶缺失或不可用，CUT 铜路断开，TARGET 远端结构不可用，LIMIT 扫描超出限制 |
| in / out | 本波至多各一件。0 无转移，−1 取消，−2 不可用，−3 堵塞。入料 1 圆石、2 深板岩圆石、3 煤或木炭。出货 1 石砖、2 深板岩砖，含入库 |
| chunk / seen | 金块所在主世界区块和最近完整观察刻，区块未绑定或刚开始观察时 seen 为 −1，下面三项占位为零 |
| sim / spawn / sync | 在 seen 刻是否进入区块模拟、自然生成检查、整区块发送方法，各项单独记录。不能由此断言刷出实体、客户端已收到数据，或没有其他同步 |
| ns | 本次命令在服务端取样和拼接正文花费的纳秒数，首次调用可能受类加载影响。未含命令解析、日志、回信、网络或常驻探针。不可当作完整延迟或每刻开销 |

UNBOUND 表示尚未绑定，line 和 wave 为 −1，区块坐标为占位。PENDING 表示等待首个匹配波次，wave 为 −1。这两种情况的 stage 都为 PENDING，进出量不可用。查询只读，不额外调用配方、事件或铜路扫描。

区块活动取自原版 1.21.1 的 `ServerLevel.tickChunk`、`NaturalSpawner.spawnForChunk` 和 `PlayerChunkSender` 发送入口。仅记录主线程在 `tickServer` 内进入过的绑定主世界区块。同一块内多个金块共享两帧标记，最后一口解绑后移除。每口存固定数量的引用与计数。诊断数据不写入世界。需关闭时只给该服务端 JVM 设置 `-Dchronon.noInspect=true`，跳过三个转换与诊断记录，`inspect` 命令不可用。保持旧测试开关 `chronon.trace` 关闭，它的逐刻比较器取样可能让撤票后的远端区块继续可读。

## 保存与恢复

控制台输入 `stop`，等进程退出。每次正常停服校验并完整复制世界，注意磁盘空间并另留备份。异常退出后，可在安装目录执行以下命令恢复到一个新目录。

~~~powershell
python -S -X utf8 live.py --recover ../cooperative-restored
~~~

恢复点为最近一次已核验的正常停服，之后的进度可能丢失。不要删除 `session.open` 或复制正在运行的世界。参见 [第 228 轮实服记录](../../experiments/228/)。

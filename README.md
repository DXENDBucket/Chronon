# Chronon · Project 100 μs

在固定的世界、规则和输入下，研究 Minecraft 服务端模拟延迟和可持续规模。100 μs 是明确负载下完整服务端 Tick 的长期挑战目标。每轮看相同工作下的耗时分布、资源代价与持续容量。

**[安装 Chronon 客户端 · Demo 12 · Java 21](dist/chronon-installer-1.21.1-demo12.jar)** · [Windows 双击入口](dist/Install%20Chronon%20Demo12.cmd) · [准备两地工厂专用服](chronon-loader/remote/README.md) · [按 K 打开工坊，D 查看两端状态](chronon-loader/client12/README.md)

两名生存玩家在相隔 512 格的工厂分送、过滤、提货。离开后工厂可以卸载，已经进入原生仓的砖仍可在另一端领取。需要独立的新世界，仅在本机 `127.0.0.1:25583` 使用。等服务端打印 `LIVE ready` 再操作。离线身份共享库存和配置权限，请勿对外开放。

**[Beyond Service · 第 328 至 330 轮](docs/stage-328-330.md)** · [主线程时间线](docs/service.html) · [入队与截止](experiments/328/README.md) · [三对实服](experiments/329/README.md) · [重开续建](experiments/330/README.md) · [离线复核](tools/beyond_service.py)

相邻两批首项一批等 34.2 μs，另一批等 58.9043 ms。762 批长等待中有 692 批入队前刚遇到空检查和截止切换。简化主通道回复每项少分配 16 字节，三对实服均值 25.02 → 27.96 ms，32 秒建成 41 → 42 块，P99 三对都上升。保留原回复。

**[Beyond FULL · 第 325 至 327 轮](docs/stage-325-327.md)** · [220 次长等待](docs/full.html) · [实际回复与派发](experiments/325/README.md) · [三对实服](experiments/326/README.md) · [冷启动续建](experiments/327/README.md) · [离线复核](tools/beyond_full.py)

同一区块的两个等待者可以收到不同结果。1,088 次降级失效都早于同一持有者的另一次直接等待结束。五次原任务标记取消后，后来者仍使用原工作。试验省去变级时的列表复制，三对完整间隔均值 21.27 → 23.95 ms，32 秒建成均为 42 块。保留原实现。

**[Beyond Retry · 第 321 至 324 轮](docs/stage-321-324.md)** · [14 服逐刻对照](docs/retry.html) · [首次分化](experiments/321/README.md) · [引用与派发](experiments/322/README.md) · [三对队列实测](experiments/323/README.md) · [冷启动续建](experiments/324/README.md) · [离线复核](tools/beyond_retry.py)

诊断服末段，旧票反复遇到已撤回登记、却仍被生成任务占用的区块。17 次长等待中，至少 99.58% 的时间与 FULL 工作派发前的等待重叠。换同步数组队列后三对末段主线程分配平均少 11.6%，卸载处理仍约 47 ms/刻，均无实际卸载。保留原队列，Demo 12 未改。

**[Beyond Admission · 第 318 至 320 轮](docs/stage-318-320.md)** · [100 次点击时间线](docs/admission.html) · [主线程入队](experiments/318/README.md) · [卸载重试](experiments/319/README.md) · [冷启动步行](experiments/320/README.md) · [离线复核](tools/beyond_admission.py)

新机重建八地工厂。98 次单刻建设中，40 次点击在换站前已排队，主线程均在换站后才看到它们。三对实服简化失败重试，完整间隔均值 26.95 → 20.68 ms，32 秒内建成 42 → 42。第二对末段重试反增 50.2%。撤下实验改动后，两份存档都能步行折返、续建和保存。未改 Demo 12。

**[Beyond Flush · 第 313 至 317 轮](docs/stage-313-317.md)** · [两服操作时间线](docs/flush.html) · [发送相位](experiments/313/README.md) · [提前刷新](experiments/314/README.md) · [冷重开](experiments/315/README.md) · [单刻放砖](experiments/316/README.md) · [拒绝后续建](experiments/317/README.md) · [离线复算](tools/beyond_flush.py)

两服都接续单中心，只改变完整接续批的刷新时机。正常三对前置中心在出站缓冲区等待的中位从 42.34 ms 降到 13.3 μs。另三对每侧 42 次单刻建设，23 次用物包提前赶到服务端，主线程检查时已经换站。两侧均未放成。撤掉实验后六个世界冷启动，原库存与新建设核验通过。未改 Demo 12。

**[Beyond Feedback · 第 309 至 312 轮](docs/stage-309-312.md)** · [逐刻连接进度](docs/feedback.html) · [重放](experiments/309/README.md) · [全部位置确认](experiments/310/README.md) · [按需回声](experiments/311/README.md) · [恢复后再建](experiments/312/README.md) · [离线复算](tools/beyond_feedback.py)

**[Beyond First Use · 第 306 至 308 轮](docs/stage-306-308.md)** · [两侧包序与建设](docs/first-use.html) · [首访重放](experiments/306/README.md) · [单中心交付与反馈](experiments/307/README.md) · [六服续建](experiments/308/README.md) · [离线复算](tools/beyond_first_use.py)

**[Beyond the Critical Path · 第 300 至 305 轮](docs/stage-300-305.md)** · [七站交互图](docs/critical-path.html) · [首圈重放](experiments/300/README.md) · [投递](experiments/301/README.md) · [跨区域前驱](experiments/302/README.md) · [逐格判空](experiments/303/README.md) · [实服等待与建设](experiments/304/README.md) · [冷重开与步行](experiments/305/README.md) · [离线复算](tools/beyond_critical_path.py)

**[Beyond Dispatch · 第 294 至 299 轮](docs/stage-294-299.md)** · [逐站交互](docs/dispatch.html) · [提前上限](experiments/294/README.md) · [发送机会](experiments/295/README.md) · [通知反例](experiments/296/README.md) · [发布后复查](experiments/297/README.md) · [冷重开续建](experiments/298/README.md) · [在途改建](experiments/299/README.md) · [离线复算](tools/beyond_dispatch.py)

**[Beyond Churn · 第 289 至 293 轮](docs/stage-289-293.md)** · [回访时间线](docs/churn.html) · [时限](experiments/289/README.md) · [改建与版本](experiments/290/README.md) · [过期反例](experiments/291/README.md) · [九服对照](experiments/292/README.md) · [步行续建](experiments/293/README.md) · [离线复算](tools/beyond_churn.py)

双客户端八地轮换，三对实服写后保留完整区块 NBT，命中 91.1%，每次目标读取分摊的存储成本 101.29 → 161.93 μs。写后和读时两次深复制的方案淘汰，保留原存储路径。四份世界回到常规服冷重开，双人在线，步行跨界返回后各放成一块新砖，库存与二次存档核对通过。

**[Beyond Backlog · 第 285 至 288 轮](docs/stage-285-288.md)** · [工作与恢复图](docs/backlog.html) · [逐票跟踪](experiments/285/README.md) · [顺序反例](experiments/286/README.md) · [十服对照](experiments/287/README.md) · [四服重开](experiments/288/README.md) · [离线复算](tools/beyond_backlog.py)

双客户端八地轮换，原碰撞三对整服均值 34.55 → 26.92 ms，恢复段累计主线程分配 53.35 → 0.72 GB。每站停两刻时，离站前已应用地形且中心参与模拟的回访 3/168 → 41/168。只停一刻时两侧都为零。首次放砖未改善，存在后续卸载顺序反例，提前结束空转只在隔离实验服使用。

**[Beyond First Contact · 第 280 至 284 轮](docs/stage-280-284.md)** · [逐站交互图](docs/first-contact.html) · [四秒慢刻](experiments/280/README.md) · [生成与发送](experiments/281/README.md) · [写入反例](experiments/282/README.md) · [十服对照](experiments/283/README.md) · [四服重开](experiments/284/README.md) · [离线复算](tools/beyond_first_contact.py)

固定支撑的三对双客户端服，远区仍读满同样的 43,008 格。每 32 格一起提交，250 ms 内建成 2/21 → 10/21，整服 P99 161.06 → 90.32 ms。停发后多分配 25.56 GB，末档实际卸载仍为零。中途写入能让位图漏掉旧记录，默认保留逐格读取。Demo 12 未变。

**[Beyond Confirmation · 第 275 至 279 轮](docs/stage-275-279.md)** · [逐站交互图](docs/confirmation.html) · [首次下落](experiments/275/README.md) · [一格地面](experiments/276/README.md) · [八服配对](experiments/277/README.md) · [冷启动](experiments/278/README.md) · [挖空反例](experiments/279/README.md) · [复算](tools/beyond_confirmation.py)

普通扫描三对双客户端，提前提供可证明不变的一格支撑，建成 11/21 → 21/21。250 ms 内只从 2 增至 3，整服均值 36.99 → 38.85 ms。真实地面可能改变时拒绝猜测。实验只在隔离服运行。[隐藏测试客户端的鼠标保护](tools/qa_cursor/README.md)不改动玩家安装。

**[Beyond Interference · 第 270 至 274 轮](docs/stage-270-274.md)** · [交互时间线](docs/interference.html) · [同配置波动](experiments/270/README.md) · [排序与回执](experiments/271/README.md) · [双人用物](experiments/272/README.md) · [四服重开](experiments/273/README.md) · [先执行者反例](experiments/274/README.md) · [阶段复算](tools/beyond_interference.py)

双人八地三对受控空区服，让取得执行权的线程直接运行排序邮箱，整服均值 34.51 → 27.88 ms，实际卸载 19,775 → 42,849。P95 上升，第三对建成从 5 站降到 3 站。同一提交序列也可能选出不同赢家，保留为隔离研究方案。定位到 12 次等待新位置确认的失败。碰撞来源见 275。

**[Beyond Region Scans · 第 261 至 269 轮](docs/stage-261-269.md)** · [空区等待](experiments/261/README.md) · [迟到写反例](experiments/262/README.md) · [三对完整服](experiments/263/README.md) · [真实混合](experiments/264/README.md) · [冷重开](experiments/265/README.md) · [生存放砖](experiments/266/README.md) · [构造时的地形](experiments/267/README.md) · [操作包](experiments/268/README.md) · [生成批次](experiments/269/README.md) · [离线复核](tools/beyond_region_scans.py)

在只写入当前普通记录的隔离世界，14 个空区域的逐列交接从 14,336 次降到 14 次。21 次首次同步取列总计 3.77 秒降到 125 毫秒。完整服务端有一对反而慢了 4.19 ms/刻，三对停发后分配都增加。原调度下，前一批的位图查询也能挡住另一列的派发，两段等待不能重复计算。迟到的旧记录会使候选答错。保留原版读取，Demo 12 不变。

**[Beyond First Visit · 第 255 至 260 轮](docs/stage-255-260.md)** · [首访与驻留](experiments/255/README.md) · [预备票三对实服](experiments/256/README.md) · [固定命令刻](experiments/257/README.md) · [任务依赖](experiments/258/README.md) · [重复观察](experiments/259/README.md) · [旧地形检查](experiments/260/README.md) · [整阶段复算](tools/beyond_first_visit.py)

双客户端八地，预测完全命中时 21 次首访同步读取合计从 6.52 秒降至 0.153 毫秒，但整服均值 38.11 → 38.46 ms，模拟进度分歧，猜错的地点还写进了存档。不采用默认加票。五段长生成调用的 208 个线程样本都在等旧地形检查，区域位图的生产者见第 261 轮。

**[Beyond Handoff · 第 250 至 254 轮](docs/stage-250-254.md)** · [双人配对](experiments/253/README.md) · [Demo 12 回归](experiments/254/README.md) · [整阶段复算](tools/beyond_handoff.py)

双人八地三对完整服，用真实续选返回唤醒主线程，全程均值 39.11 → 32.09 ms，末档 49.91 → 14.42 ms。全程 P95 三对均升高。独立计时对照出现越过临时预算的反例。等待机制不进入发行版，下一步追首访玩家同步等待。

**[Beyond Progress · 第 244 至 249 轮](docs/stage-244-249.md)** · [交接与尾债时间线](docs/progress.html) · [双人及冷启动](experiments/248/README.md) · [整阶段复算](tools/beyond_progress.py)

双客户端八地轮转，短等真实回执后的续选，三对关内部诊断的整服均值从 36.14 降到 27.61 ms。全程 P99 两对上升。宿主进度改变，研究变换保持隔离，Demo 12 不含此路径。

**[Beyond Readiness · 第 235 至 243 轮](docs/stage-235-243.md)** · [双人实测](experiments/238/README.md) · [卸载时间线](docs/readiness.html) · [整阶段复算](tools/beyond_readiness.py)

[Demo 11 安装器](dist/chronon-installer-1.21.1-demo11.jar) · [原双人工坊专用服](chronon-loader/cooperative/README.md) · [原客户端](chronon-loader/client11/README.md)

同机双客户端可合作投料、拆改铜路、过滤提货，用产物继续建造。使用独立 1.21.1 版本和新世界。本机专用服地址为 `127.0.0.1:25582`，离线身份，共享配置，不向外网开放。旧工坊继续使用 [Demo 10 安装器](dist/chronon-installer-1.21.1-demo10.jar) 或 [Demo 9.1 安装器](dist/chronon-installer-1.21.1-demo9.jar)。

**[Beyond Coverage · 第 226 至 234 轮](docs/stage-226-234.md)** · [两人实测](experiments/229/README.md) · [三组区块逐刻对照](docs/coverage.html) · [整阶段复算](tools/beyond_coverage.py)

Windows 下运行 `python tools/continuity.py --copy-goal` 可直接复制并核对[下一阶段完整 Goal](docs/roadmap.md#可复制目标)。仅查看正文用 `--goal`。

**[Beyond Chunks · 第 219 至 225 轮](docs/stage-219-225.md)** · [客户端实拍](experiments/221/demo10/workshop.png) · [双仓实服](experiments/222/README.md) · [多人延迟](docs/chunks.html) · [逐格查看共同激活](docs/witness.html) · [阶段复算](tools/beyond_chunks.py)

**[Beyond Tick · 第 214 至 218 轮](docs/stage-214-218.md)** · [启动 Chronon Loader Demo 9](chronon-loader/power/README.md) · [逐刻对照](docs/tick.html) · [完整循环](experiments/214/README.md) · [原版计划刻](experiments/215/README.md) · [百万读者](experiments/217/README.md) · [供电工坊](experiments/218/README.md) · [阶段复算](tools/beyond_tick.py)

**[Beyond Visibility · 第 207 至 213 轮](docs/stage-207-213.md)** · [启动 Chronon Loader Demo 8](chronon-loader/depot/README.md) · [逐刻对照](docs/visibility.html) · [玩家查仓与 40,960 件出库](experiments/213/README.md) · [受控写入](experiments/211/README.md) · [玩家在线成本](experiments/207/README.md) · [整阶段复算](tools/beyond_visibility.py)

**[Beyond Host · 第 200 至 206 轮](docs/stage-200-206.md)** · [启动 Chronon Loader Demo 7](chronon-loader/network/README.md) · [逐刻对照](docs/host.html) · [1,024 端口在线实测](experiments/206/README.md) · [跨模组执行](experiments/204/README.md) · [玩家存档错代](experiments/203/README.md) · [宿主成本](experiments/200/README.md) · [整阶段复算](tools/beyond_host.py)

**[Beyond Ownership · 第 192 至 199 轮](docs/stage-192-199.md)** · [启动 Chronon Loader Demo 6](chronon-loader/buildable/README.md) · [逐刻对照](docs/ownership.html) · [库存归属](experiments/193/README.md) · [存档错代](experiments/195/README.md) · [生产工坊](experiments/198/README.md) · [压力上限](experiments/199/README.md) · [整阶段复算](tools/beyond_ownership.py)

**[Beyond Polling · 第 186 至 191 轮](docs/stage-186-191.md)** · [启动 Chronon Loader Demo 5](chronon-loader/industrial/README.md) · [服务端逐刻对照](docs/polling.html) · [独立模拟宿主](experiments/187/README.md) · [增量维护](experiments/189/README.md) · [玩家存档恢复](experiments/191/README.md) · [整阶段复算](tools/beyond_polling.py)

**[Beyond Observation · 第 181 至 185 轮](docs/stage-181-185.md)** · [启动 Chronon Loader Demo 4](chronon-loader/foundry/README.md) · [实服交互比较](docs/observation.html) · [一亿条预付线](experiments/182/README.md) · [自动保存](experiments/184/README.md) · [只读观察与持续容量](experiments/185/README.md) · [整阶段复算](tools/beyond_observation.py)

**[Beyond Representation · 第 176 至 180 轮](docs/stage-176-180.md)** · [启动 Chronon Loader Demo 3](chronon-loader/workshop/README.md) · [百万线逐刻图](docs/representation.html) · [十万条同相位例外](experiments/178/README.md) · [并行压缩](experiments/179/README.md) · [满桶与冷启](experiments/180/README.md) · [整阶段复算](tools/beyond_representation.py)

**[Beyond Laboratory · 第 172 至 175 轮](docs/stage-172-175.md)** · [启动 Chronon Loader Demo 2](chronon-loader/live/README.md) · [离线逐刻与写入时间轴](docs/workshop.html) · [原生局部暂停](experiments/173/README.md) · [写入等待](experiments/174/README.md) · [24 栈交叉试验](experiments/175/README.md) · [整阶段复算](tools/beyond_laboratory.py)

**[Beyond Mutation · 第 165 至 171 轮](docs/stage-165-171.md)** · [启动 Chronon Loader Demo 1](chronon-loader/README.md) · [同步交付逐刻图](docs/mutation.html) · [272,384 条线](experiments/166/README.md) · [311,296 条线](experiments/167/README.md) · [24 栈长测](experiments/168/README.md) · [整阶段复算](tools/beyond_mutation.py)

**[Beyond Serialization · 第 157 至 164 轮](docs/stage-157-164.md)** · [19 段交叉对照](docs/crossover.html) · [逐栈编码成本](docs/serialization.html) · [155,648 条线](experiments/158/README.md) · [272,384 条线](experiments/161/README.md) · [三模组恢复](experiments/162/README.md) · [整阶段复算](tools/beyond_serialization.py)

**[Beyond Delivery · 第 149 至 156 轮](docs/stage-149-156.md)** · [18 个进程逐刻对照](docs/delivery.html) · [155,648 条同步线](experiments/154/README.md) · [24 栈自然保存](experiments/155/README.md) · [233,472 条线](experiments/156/README.md) · [三模组转运](experiments/151/README.md) · [整阶段复算](tools/beyond_delivery.py)

**[Beyond Inventories · 第 139 至 148 轮](docs/stage-139-148.md)** · [回放消失的一刻](experiments/146/pulse.html) · [24 栈直接保存](experiments/145/README.md) · [155,648 条生产线](experiments/147/README.md) · [在线写回证明](experiments/148/proof.md) · [整阶段复算](tools/beyond_inventories.py)

**[Beyond Callbacks · 第 131 至 138 轮](docs/stage-131-138.md)** · [回放双模组交互](experiments/136/replay.html) · [跨宿主冷启](experiments/138/README.md) · [24 栈逐槽核验](experiments/135/README.md) · [77,824 条线](experiments/137/README.md) · [整阶段复算](tools/beyond_callbacks.py)

**[Beyond Objects · 第 123 至 130 轮](docs/stage-123-130.md)** · [在原版服加载外部模组](experiments/127/README.md) · [24 栈交互曲线](experiments/128/latency.html) · [哪些世界看起来相同](experiments/129/observations.html) · [整阶段复算](tools/beyond_objects.py)

[第 92 至 122 轮阶段总结](docs/stage-92-122.md) · [单栈整服配对](experiments/121/README.md) · [前次长测曲线](experiments/122/latency.html) · [长期瓶颈与预算](experiments/122/README.md)

[第 61 至 90 轮阶段总结](docs/stage-61-90.md) · [追加验证 · 资源采样干扰](experiments/91/README.md) · [61,440 条真实供料线逐刻对照](experiments/90/latency.html) · [上阶段总结](docs/stage-51-60.md) · [第 60 轮容量图](experiments/60/capacity.html)

**接续研究**　[当前证据与下一问](docs/current.md) · [下一阶段路线图](docs/roadmap.md) · [长期目标与验证方法](docs/research.md) · [实验模板](experiments/TEMPLATE.md) · [代理工作约定](AGENTS.md)

**研究助手**　[独立审查、调度反例与跨领域选题](docs/assist.md) · `python -S -X utf8 tools/assist.py --demo` 可离线查看三个样例。仅显式指定 `--send` 时调用 API。

在仓库根目录运行 `python tools/continuity.py` 可查看交接。只检查入口时加 `--check`。它只读本地文件，检查编号报告、交接栏目、发布库引用和入口链接。数据可信度、行为与性能由各轮的专用验证程序和人工复核判断。

**给玩家**　[Chronon Meter 独立查询模组](dist/chronon-meter-neoforge-1.21.1-0.1.0-alpha.1.jar) · [用 `/chronon` 查看最近的服务端 Tick 耗时](docs/meter.md)

**给模组作者**　[Chronon 0.1.0-alpha.5 库](dist/chronon-neoforge-1.21.1-0.1.0-alpha.5.jar) · [压机迁移与调度 API](docs/scheduler.md) · [批量查询接入](docs/library.md)

[实验 254　带通知的 Demo 12 双客户端、存档与冷启动](experiments/254/README.md)

[实验 253　不自旋的真实唤醒、计时对照与首访慢刻](experiments/253/README.md)

[实验 252　等待信号、暂停对齐与保护退出](experiments/252/README.md)

[实验 251　代做一次排序和忙邮箱的失效反例](experiments/251/README.md)

[实验 250　续批在哪一步跨过刻界](experiments/250/README.md)

[实验 249　逐次检查预算、续批身份与实际模拟坐标](experiments/249/README.md)

[实验 248　带交接实验的双人生存与冷启动](experiments/248/README.md)

[实验 247　关掉内部跟踪，检验八地收益与退化](experiments/247/README.md)

[实验 246　在原有检查前等待一次排序器返回](experiments/246/README.md)

[实验 245　非 FULL 任务赢得了哪些选择](experiments/245/README.md)

[实验 244　同一段未派发历史的多种解释](experiments/244/README.md)

[实验 243　沿同一任务查找 FULL 的生产者](experiments/243/README.md)

[实验 242　首访时玩家实际等的是哪个区块](experiments/242/README.md)

[实验 241　生成依赖与续调的分界](experiments/241/README.md)

[实验 240　卸载与其他工作排队的时间重叠](experiments/240/README.md)

[实验 239　旧票能提交新撤票吗，省掉分配有什么用](experiments/239/README.md)

[实验 238　Demo 12 · 两地玩家与真实卸载、提货和冷启](experiments/238/README.md)

[实验 237　原生异地仓、过期观察与撤票反例](experiments/237/README.md)

[实验 236　生成引用、重新激活和完整恢复](experiments/236/README.md)

[实验 235　独立队列中的提交顺序反例](experiments/235/README.md)

[实验 234　卸载队列在等待什么](experiments/234/README.md)

[实验 233　从每十六刻传送一次到每刻传送](experiments/233/README.md)

[实验 232　精确距离按需复用的整服成本](experiments/232/README.md)

[实验 231　跳过单值分区的临时索引展开](experiments/231/README.md)

[实验 230　旁观、强加载和不同的模拟资格](experiments/230/README.md) · [同屏逐格回放](docs/coverage.html)

[实验 229　Demo 11 · 两名生存玩家建改、提货与冷启](experiments/229/README.md)

[实验 228　Demo 11 · 末件争用、诊断与观测副作用](experiments/228/README.md)

[实验 227　铜路分配、普通难度与卸载序列化](experiments/227/README.md)

[实验 226　按判定时刻复算真实双人覆盖](experiments/226/README.md)

[实验 225　两个玩家能否共同激活一个区块](experiments/225/README.md) · [实服逐格回放](docs/witness.html)

[实验 224　模拟和自然刷怪的覆盖范围](experiments/224/README.md)

[实验 223　哪些区块可以省去本刻的模拟资格查询](experiments/223/README.md)

[实验 222　Demo 10 · 跨区块双仓配送](experiments/222/README.md) · [安装和扩建工坊](chronon-loader/factory/README.md)

[实验 221　Demo 10 · 客户端工坊控制与实物提货](experiments/221/README.md)

[实验 220　冲刺预算、保存资格和卸载回调](experiments/220/README.md)

[实验 219　玩家覆盖、模拟范围和刻间工作](experiments/219/README.md) · [逐窗对照](docs/chunks.html)

[实验 218　双电源工坊与原版调度交叉验证](experiments/218/README.md)

[实验 217　多件写入与百万读者的有序发布](experiments/217/README.md)

[实验 216　Demo 9 · 双电源铜管工坊](experiments/216/README.md)

[实验 215　原版方块和流体计划刻的有序队列](experiments/215/README.md)

[实验 214　两次 Tick 之间的真实工作](experiments/214/README.md)

[实验 213　持续查仓与刻间工作](experiments/213/README.md)

[实验 212　分仓与合仓的存储和实物交付](experiments/212/README.md)

[实验 211　受控写入后需要重查多少桶](experiments/211/README.md)

[实验 210　玩家、桶和账本的恢复边界](experiments/210/README.md)

[实验 209　Demo 8　生存铜管工坊与原生仓储](experiments/209/README.md)

[实验 208　按写入范围复查库存](experiments/208/README.md)

[实验 207　有玩家以后的区块和连接成本](experiments/207/README.md)

[实验 206　铜管网络的实物规模与在线成本](experiments/206/README.md)

[实验 205　首次广播与运行时等待](experiments/205/README.md)

[实验 204　从四个声明到实服联合执行](experiments/204/README.md)

[实验 203　玩家在线时的跨系统恢复](experiments/203/README.md)

[实验 202　Demo 7　跨区块铜线工坊](experiments/202/README.md)

[实验 201　独立宿主的跨模组执行计划](experiments/201/README.md)

[实验 200　宿主调用计数与墙钟保存](experiments/200/README.md)

[实验 199　完整实服的逐项观察容量](experiments/199/README.md)

[实验 198　64 个真实端口持续制砖](experiments/198/README.md)

[实验 197　直接调用版的生存建造复测](experiments/197/README.md)

[实验 196　封闭端口与紧凑账本](experiments/196/README.md)

[实验 195　自然保存错代与工坊恢复](experiments/195/README.md)

[实验 194　Demo 6 生存建造与跨口交付](experiments/194/README.md)

[实验 193　逐槽库存、紧凑表示和可变引用](experiments/193/README.md)

[实验 192　生产路径直接调用](experiments/192/README.md)

[实验 191　增量备份与真实工坊冷启动](experiments/191/README.md)

[实验 190　停服副本的分块去重与恢复](experiments/190/README.md)

[实验 189　局部失效、同步增量与同刻改回](experiments/189/README.md)

[实验 188　双料制砖工坊与跨口冷启动](experiments/188/README.md)

[实验 187　独立模拟宿主与终值合约](experiments/187/README.md)

[实验 186　直接读取与共享观察](experiments/186/README.md)

[实验 185　同刻共享木桶读数与持续容量](experiments/185/README.md)

[实验 184　连续账本与原版自动保存](experiments/184/README.md)

[实验 183　20 TPS 入口预测与交替反例](experiments/183/README.md)

[实验 182　一亿预付线与 8192 对真实木桶](experiments/182/README.md)

[实验 181　双向工坊、跨端口领取与整代恢复](experiments/181/README.md)

[实验 180　满桶、撤桶与跨实现重启](experiments/180/README.md)

[实验 179　区域记录的有界并行准备](experiments/179/README.md)

[实验 178　十万条同相位例外需要遍历吗](experiments/178/README.md)

[实验 177　百万线生存工坊与冷启动](experiments/177/README.md)

[实验 176　压缩字节差异来自哪里](experiments/176/README.md)

[实验 175　在同一进程内交替 24 栈供料](experiments/175/README.md)

[实验 174　固定写入仍要等多久](experiments/174/README.md)

[实验 173　一条线被暂停后还能共享吗](experiments/173/README.md)

[实验 172　原版玩家进入独立工坊](experiments/172/README.md)

[实验 171　最后九刻，少了 490 万次派发，多了写入等待](experiments/171/README.md)

[实验 170　最后两个在途物品能否仍按有序流交付](experiments/170/README.md)

[实验 169　可独立启动的 Loader 和 Engine](experiments/169/README.md)

[实验 168　24 栈，23 次补料都快，普通交付反而更慢](experiments/168/README.md)

[实验 167　311,296 条线，补料三对都快，整段三对都慢](experiments/167/README.md)

[实验 166　272,384 条线，补料入口能省多少](experiments/166/README.md)

[实验 165　耗尽后，零也是一种库存状态](experiments/165/README.md)

[实验 164　在同一进程交换编码器](experiments/164/README.md)

[实验 163　两个同库存的成品桶可以有不同名字](experiments/163/README.md)

[实验 162　两个库存字与待执行的比较器](experiments/162/README.md)

[实验 161　56 区块与 272,384 条双栈线](experiments/161/README.md)

[实验 160　48 区块的三档双栈对照](experiments/160/README.md)

[实验 159　24 栈长测，少分配是否一定更快](experiments/159/README.md)

[实验 158　四个样本能否缩短保存尖峰](experiments/158/README.md)

[实验 157　每类方块实体只问一次，能否写出同一份 NBT](experiments/157/README.md)

[实验 156　48 个区块，233,472 条同步线能否追回欠时](experiments/156/README.md)

[实验 155　两次自然保存，24 栈能否按交付位置运行到底](experiments/155/README.md)

[实验 154　保留逐项事件，输入和冷却由交付位置决定](experiments/154/README.md)

[实验 153　上桶最后一件应在什么时候清除](experiments/153/README.md)

[实验 152　只凭交付位置能还原整条线吗](experiments/152/README.md)

[实验 151　两个生产者之间的第三个模组](experiments/151/README.md)

[实验 150　每台仍发两次真实事件，交付能快多少](experiments/150/README.md)

[实验 149　漏斗中下一件相同的圆石，必须真的换进来吗](experiments/149/README.md)

[实验 148　在线写回的竞争比能约束哪些代价](experiments/148/README.md)

[实验 147　155,648 条生产线，紧凑库存能否改变交付瓶颈](experiments/147/README.md)

[实验 146　比较器能否在不改槽位时看到物品](experiments/146/README.md)

[实验 145　24 栈深桶能否一直用同步前缀交付和保存](experiments/145/README.md)

[实验 144　借出四个可写栈，是否要展开整组库存](experiments/144/README.md)

[实验 143　双栈供料扩到 32 个区块后，能否维持每秒 20 刻](experiments/143/README.md)

[实验 142　共享输出桶产量，单栈整服有收益吗](experiments/142/README.md)

[实验 141　用一个进度位置描述一整组输出桶](experiments/141/README.md)

[实验 140　模拟、保存和增量同步能否共用一份槽数据](experiments/140/README.md)

[实验 139　两个模组同刻写同一槽，比较器会发现少写了哪一步](experiments/139/README.md)

[实验 138　两个独立模组能否跨宿主交换执行到一半的世界](experiments/138/README.md)

[实验 137　十六个区块的双栈供料能撑到多少条线](experiments/137/README.md)

[实验 136　两个模组可否在真实库存上执行八路批处理](experiments/136/README.md)

[实验 135　复用物品栈能否扛过 24 栈和两次自然保存](experiments/135/README.md)

[实验 134　能否连库存一起推进，只在有人读取时停下](experiments/134/README.md)

[实验 133　一件圆石能否省去两次拆栈](experiments/133/README.md)

[实验 132　消除还原与一次出口检查，真实交付会更快吗](experiments/132/README.md)

[实验 131　两个独立模组能否在同一刻互相改变生产结果](experiments/131/README.md)

[实验 130　交付前还原全部进度，还是轮到哪组才还原](experiments/130/README.md)

[实验 129　世界需要记住每台机器的进度吗](experiments/129/README.md)

[实验 128　共用一只时钟和区块内物品字典的长测](experiments/128/README.md)

[实验 127　在原版独立服务端启动 Chronon 并加载外部模组](experiments/127/README.md)

[实验 126　普通刻减少写回，交付刻能否承受展开](experiments/126/README.md)

[实验 125　两只时钟能代替 1,024 台压机逐刻写回吗](experiments/125/README.md)

[实验 124　同一区块只编码一次同种同数量的石头](experiments/124/README.md)

[实验 123　库存存档有多少工作在重复](experiments/123/README.md)

[实验 122　从空桶生产 24 栈，复查两个均值和尾延迟](experiments/122/README.md) · [交互曲线](experiments/122/latency.html) · [汇总](experiments/122/summary.csv) · [方法](experiments/122/method.md)

[实验 121　从未优化原始路径直接复测到 4.82 ms](experiments/121/README.md) · [汇总](experiments/121/summary.csv) · [方法](experiments/121/method.md)

[实验 120　用相同库存量分离满槽扫描的代价](experiments/120/README.md) · [汇总](experiments/120/summary.csv) · [方法](experiments/120/method.md)

[实验 119　同一世界建场前能到 100 μs 吗](experiments/119/README.md) · [汇总](experiments/119/summary.csv) · [方法](experiments/119/method.md)

[实验 118　跳过满槽前必须排除外部引用](experiments/118/README.md) · [汇总](experiments/118/summary.csv) · [方法](experiments/118/method.md)

[实验 117　冷启动能恢复库存，能恢复顺序吗](experiments/117/README.md) · [汇总](experiments/117/summary.csv) · [方法](experiments/117/method.md)

[实验 116　同步写回的进度能否直接保存](experiments/116/README.md) · [汇总](experiments/116/summary.csv) · [方法](experiments/116/method.md)

[实验 115　不到千分之二的错相足以击穿所有分组](experiments/115/README.md) · [分组宽度](experiments/115/summary.csv) · [方法](experiments/115/method.md)

[实验 114　连续分组能否收回错相的损失](experiments/114/README.md) · [汇总](experiments/114/summary.csv) · [方法](experiments/114/method.md)

[实验 113　禁止越过前组回调提前写入](experiments/113/README.md) · [汇总](experiments/113/summary.csv) · [方法](experiments/113/method.md)

[实验 112　一条生产线晚一刻会拖慢多少](experiments/112/README.md) · [汇总](experiments/112/summary.csv) · [方法](experiments/112/method.md)

[实验 111　在 16 个区块里扩到 76,800 条供料线](experiments/111/README.md) · [汇总](experiments/111/summary.csv) · [方法](experiments/111/method.md)

[实验 110　普通慢刻与交付慢刻的来源不同](experiments/110/README.md) · [汇总](experiments/110/summary.csv) · [方法](experiments/110/method.md)

[实验 109　自然保存并不等于此刻编码所有脏区块](experiments/109/README.md) · [汇总](experiments/109/summary.csv) · [方法](experiments/109/method.md)

[实验 108　二十四栈持续供料，短窗结论不能外推](experiments/108/README.md) · [汇总](experiments/108/summary.csv) · [方法](experiments/108/method.md)

[实验 107　真实补料后，13 个慢刻都在编码区块](experiments/107/README.md) · [汇总](experiments/107/summary.csv) · [方法](experiments/107/method.md)

[实验 106　固定产线的两个均值目标同时通过](experiments/106/README.md) · [汇总](experiments/106/summary.csv) · [方法](experiments/106/method.md)

[实验 105　回调前可以绑定桶，不能绑定空位](experiments/105/README.md) · [汇总](experiments/105/summary.csv) · [方法](experiments/105/method.md)

[实验 104　共同推进让三次完整服务端均值进入 10 ms](experiments/104/README.md) · [汇总](experiments/104/summary.csv) · [方法](experiments/104/method.md)

[实验 103　真实服让一组机器共用接下来的七次推进](experiments/103/README.md) · [汇总](experiments/103/summary.csv) · [方法](experiments/103/method.md)

[实验 102　所有转运都成功，能否直接共享后七刻](experiments/102/README.md) · [汇总](experiments/102/summary.csv) · [方法](experiments/102/method.md)

[实验 101　完整推拉路径省下多少时间](experiments/101/README.md) · [汇总](experiments/101/summary.csv) · [方法](experiments/101/method.md)

[实验 100　按原顺序连做同一漏斗的两次搬运](experiments/100/README.md) · [汇总](experiments/100/summary.csv) · [方法](experiments/100/method.md)

[实验 99　推入和取入实际经过不同的入口](experiments/99/README.md) · [汇总](experiments/99/summary.csv) · [方法](experiments/99/method.md)

[实验 98　同刻两次清脏，哪里会漏写](experiments/98/README.md) · [汇总](experiments/98/summary.csv) · [方法](experiments/98/method.md)

[实验 97　把区块查找移出反复标脏的路径](experiments/97/README.md) · [汇总](experiments/97/summary.csv) · [方法](experiments/97/method.md)

[实验 96　回调修改下一台机器，已经执行的前缀怎么办](experiments/96/README.md) · [汇总](experiments/96/summary.csv) · [方法](experiments/96/method.md)

[实验 95　用已核对的真实顺序直接执行机器和漏斗](experiments/95/README.md) · [汇总](experiments/95/summary.csv) · [方法](experiments/95/method.md)

[实验 94　轮换抽样能把交付成本分准吗](experiments/94/README.md) · [抽样分段](experiments/94/parts.csv) · [方法](experiments/94/method.md)

[实验 93　同一刻里要同时省下哪些工作](experiments/93/README.md) · [汇总](experiments/93/summary.csv) · [方法](experiments/93/method.md)

[实验 92　关闭同步采样后重测完整服务端](experiments/92/README.md) · [汇总](experiments/92/summary.csv) · [方法](experiments/92/method.md)

[实验 91　统计窗口之外的 150 ms 去了哪里](experiments/91/README.md) · [汇总](experiments/91/summary.csv) · [追赶曲线](experiments/91/phase.html) · [方法](experiments/91/method.md)

[实验 90　满供料下的九个连续窗口](experiments/90/README.md) · [汇总](experiments/90/summary.csv) · [逐刻图](experiments/90/latency.html) · [方法](experiments/90/method.md)

[实验 89　绕过非空取料的通用路径值得吗](experiments/89/README.md) · [汇总](experiments/89/summary.csv) · [方法](experiments/89/method.md)

[实验 88　非空取料，标脏时刻的库存也要相同](experiments/88/README.md) · [汇总](experiments/88/summary.csv) · [方法](experiments/88/method.md)

[实验 87　保留标脏，重定向漏斗的静态通知](experiments/87/README.md) · [汇总](experiments/87/summary.csv) · [方法](experiments/87/method.md)

[实验 86　在一次漏斗搬运中途撤销许可](experiments/86/README.md) · [汇总](experiments/86/summary.csv) · [方法](experiments/86/method.md)

[实验 85　强制保存会漏掉未标脏的七刻进度](experiments/85/README.md) · [汇总](experiments/85/summary.csv) · [方法](experiments/85/method.md)

[实验 84　运输通知压低尖峰，也增加了部分慢刻](experiments/84/README.md) · [汇总](experiments/84/summary.csv) · [方法](experiments/84/method.md)

[实验 83　运输链可跳过哪些邻居通知](experiments/83/README.md) · [汇总](experiments/83/summary.csv) · [方法](experiments/83/method.md)

[实验 82　上桶持续供料后的同步搬运尖峰](experiments/82/README.md) · [汇总](experiments/82/summary.csv) · [方法](experiments/82/method.md)

[实验 81　把 16 区块加到 76 层](experiments/81/README.md) · [汇总](experiments/81/summary.csv) · [方法](experiments/81/method.md)

[实验 80　恢复任意监听器的单刻成本](experiments/80/README.md) · [汇总](experiments/80/summary.csv) · [方法](experiments/80/method.md)

[实验 79　平坦循环放在哪里会改变结论](experiments/79/README.md) · [汇总](experiments/79/summary.csv) · [方法](experiments/79/method.md)

[实验 78　恢复一致后要不要立即合并](experiments/78/README.md) · [汇总](experiments/78/summary.csv) · [方法](experiments/78/method.md)

[实验 77　零星写入会展开多少组](experiments/77/README.md) · [汇总](experiments/77/summary.csv) · [方法](experiments/77/method.md)

[实验 76　连续同状态的长度决定能否合并](experiments/76/README.md) · [汇总](experiments/76/summary.csv) · [方法](experiments/76/method.md)

[实验 75　相邻机器共享一份权威状态](experiments/75/README.md) · [汇总](experiments/75/summary.csv) · [方法](experiments/75/method.md)

[实验 74　顺序摘要可以精确合并吗](experiments/74/README.md) · [汇总](experiments/74/summary.csv) · [方法](experiments/74/method.md)

[实验 73　电力频繁变化时的改期代价](experiments/73/README.md) · [汇总](experiments/73/summary.csv) · [方法](experiments/73/method.md)

[实验 72　稀疏位图在整批交付时反而更慢](experiments/72/README.md) · [汇总](experiments/72/summary.csv) · [方法](experiments/72/method.md)

[实验 71　用顺位推算可观察进度](experiments/71/README.md) · [汇总](experiments/71/summary.csv) · [方法](experiments/71/method.md)

[实验 70　同步交付的事件派发预算](experiments/70/README.md) · [汇总](experiments/70/summary.csv) · [方法](experiments/70/method.md)

[实验 69　默认调度的持续生产容量](experiments/69/README.md) · [窗口](experiments/69/windows.csv) · [方法](experiments/69/method.md)

[实验 68　供电和完工通知分开计时](experiments/68/README.md) · [配对](experiments/68/effects.csv) · [方法](experiments/68/method.md)

[实验 67　在 Before 内撤销整批布局许可](experiments/67/README.md) · [反例](experiments/67/summary.csv) · [方法](experiments/67/method.md)

[实验 66　空拉取与进度通知的整服交叉对照](experiments/66/README.md) · [分阶段](experiments/66/summary.csv) · [方法](experiments/66/method.md)

[实验 65　漏斗在能力查询前判空](experiments/65/README.md) · [时序](experiments/65/summary.csv) · [方法](experiments/65/method.md)

[实验 64　进度许可字段的整服收益](experiments/64/README.md) · [配对](experiments/64/pairs.csv) · [方法](experiments/64/method.md)

[实验 63　独立内核中的成员判断](experiments/63/README.md) · [配对](experiments/63/pairs.csv) · [内核](experiments/63/Member63.java)

[实验 62　处理器落点与进度路径的交互](experiments/62/README.md) · [差值](experiments/62/effects.csv) · [复现](experiments/62/method.md)

[实验 61　同进程拆分查表与进度通知](experiments/61/README.md) · [判据](experiments/61/verdict.csv) · [复现](experiments/61/method.md)

[实验 60　固定布局的保存标记与邻居通知](experiments/60/README.md) · [逐刻图](experiments/60/capacity.html) · [配对](experiments/60/pairs.csv) · [复现](experiments/60/method.md)

[实验 59　全员持续生产的容量分界](experiments/59/README.md) · [逐档](experiments/59/summary.csv) · [窗口](experiments/59/windows.csv) · [方法](experiments/59/method.md)

[实验 58　重读置位槽的真实部署成本](experiments/58/README.md) · [结论表](experiments/58/verdict.csv) · [分布](experiments/58/summary.csv) · [方法](experiments/58/method.md)

[实验 57　只重读置位的槽](experiments/57/README.md) · [工作量](experiments/57/summary.csv) · [深度](experiments/57/depth.csv) · [方法](experiments/57/method.md)

[实验 56　引用掩码与木桶取空后的残留引用](experiments/56/README.md) · [逐项对照](experiments/56/summary.csv) · [方法](experiments/56/method.md)

[实验 55　同进程交替检查原版空桶](experiments/55/README.md) · [判定](experiments/55/verdict.csv) · [配对](experiments/55/pairs.csv) · [方法](experiments/55/method.md)

[实验 54　27 格的物品栈都没换，能否沿用空桶结论](experiments/54/README.md) · [策略汇总](experiments/54/summary.csv) · [真实抽取](experiments/54/runs/cache54-0.csv) · [复现](experiments/54/method.md)

[实验 53　同一进程里换一组核心会差多少](experiments/53/README.md) · [配对差](experiments/53/pairs.csv) · [核心落点](experiments/53/cores.csv) · [复现](experiments/53/method.md)

[实验 52　4,096 个漏斗查空桶还要试多少格](experiments/52/README.md) · [调用次数](experiments/52/counts.csv) · [槽位对照](experiments/52/slots.csv) · [复现](experiments/52/method.md)

[实验 51　少量生产能否替代满载历史](experiments/51/README.md) · [24 个进程时序](experiments/51/history.html) · [判据](experiments/51/decisions.csv) · [逐组对照](experiments/51/contrasts.csv) · [复现](experiments/51/method.md)

[实验 50　同样 64 台有料，之前的负载会改变快慢吗](experiments/50/README.md) · [交互对照](experiments/50/history.html) · [进程组差异](experiments/50/interaction.csv) · [飞行记录器诊断](experiments/50/diagnostic.csv) · [方法与复现](experiments/50/method.md)

[实验 49　空压机每刻少查一次红石，值得吗](experiments/49/README.md) · [逐刻配对](experiments/49/guard.html) · [调用反例](experiments/49/observe.csv) · [整刻分布](experiments/49/summary.csv) · [方法与复现](experiments/49/method.md)

[实验 48　压机改坏了，能在第一处玩法分歧抓住它吗](experiments/48/README.md) · [逐刻回放](experiments/48/replay.html) · [普通模组](examples/line-mod/README.md) · [四种错误](experiments/48/first.csv) · [方法与复现](experiments/48/method.md)

[实验 47　正常 20 TPS 下，扣掉查询后还在做什么](experiments/47/README.md) · [逐刻交互图](experiments/47/budget.html) · [整刻分布](experiments/47/summary.csv) · [方法与复现](experiments/47/method.md)

[实验 46　相同的附件能省掉一次写入吗](experiments/46/README.md) · [交互反例与实测](experiments/46/attachments.html) · [逐笔比较](experiments/46/trace.csv) · [方法与复现](experiments/46/method.md)

[实验 45　每次只写 144 字节，为什么要同步三次](experiments/45/README.md) · [逐刻时间轴](experiments/45/timeline.html) · [维度附件队列](experiments/45/attachments.csv) · [方法与复现](experiments/45/method.md)

[实验 44　少做测量，重复存档的收益还在吗](experiments/44/README.md) · [切换观测强度](experiments/44/observer.html) · [逐刻文件与 GC](experiments/44/events.csv) · [方法与复现](experiments/44/method.md)

[实验 43　少写实体记录，完整 Tick 能省多少](experiments/43/README.md) · [切换负载与路径](experiments/43/host.html) · [配对效果](experiments/43/effects.csv) · [方法与复现](experiments/43/method.md)

[实验 42　相同的实体记录还要写回吗](experiments/42/README.md) · [切换写回策略](experiments/42/confirmed.html) · [配对效果](experiments/42/effects.csv) · [方法与复现](experiments/42/method.md)

[实验 41　同样的实体数据会再写一次吗](experiments/41/README.md) · [逐区块查看](experiments/41/entities.html) · [文件调用与字节](experiments/41/flow.csv) · [方法与复现](experiments/41/method.md)

[实验 40　同一区块连改 12 次，实际写了几次](experiments/40/README.md) · [逐桶查看保存版本](experiments/40/cadence.html) · [提交与区域写入](experiments/40/flow.csv) · [方法与复现](experiments/40/method.md)

[实验 39　提前压缩会白做多少次](experiments/39/README.md) · [四种更新顺序与压缩策略](experiments/39/schedule.html) · [配对差值](experiments/39/effects.csv) · [方法与复现](experiments/39/method.md)

[实验 38　同一区块改几次，合并写回才划算](experiments/38/README.md) · [切换负载和读档时机](experiments/38/fold.html) · [进程差值](experiments/38/effects.csv) · [方法与复现](experiments/38/method.md)

[实验 37　只写差分，什么时候才算存好了](experiments/37/README.md) · [拖动日志截断点与试算导出预算](experiments/37/wal.html) · [逐区块差异](experiments/37/fields.csv) · [方法与复现](experiments/37/method.md)

[实验 36　区域文件写完头后还在做什么](experiments/36/README.md) · [三条路径与进程差异](experiments/36/region.html) · [故障对照](experiments/36/runs/guards.csv) · [方法与复现](experiments/36/method.md)

[实验 35　同一批区块，服务端的时间花在哪里](experiments/35/README.md) · [分段图与期限计算器](experiments/35/stages.html) · [宿主与独立回放](experiments/35/comparison.csv) · [测量与复现](experiments/35/method.md)

[实验 34　提前到达能消除跨批积压吗](experiments/34/README.md) · [逐批图与期限计算器](experiments/34/release.html) · [串行工作量](experiments/34/serial.csv) · [推导与复现](experiments/34/method.md)

[实验 33　同时写 40 个区块，合并 level.dat 还能省多少](experiments/33/README.md) · [逐批交互图](experiments/33/duet.html) · [回放与宿主](experiments/33/stages.csv) · [复现](experiments/33/method.md)

[实验 32　level.dat 的两次同步写入值得合并吗](experiments/32/README.md) · [逐次交互图](experiments/32/sync.html) · [分割点与计时](experiments/32/method.md) · [配对差值](experiments/32/effects.csv)

[实验 31　元数据慢写与区域写入](experiments/31/README.md) · [跨轮逐刻图](experiments/31/entry.html) · [连续停顿上界](experiments/31/method.md) · [整刻预算](experiments/31/budgets.csv)

[实验 30　单线程预压缩能赶上下一批保存吗](experiments/30/README.md) · [逐批交接图](experiments/30/lanes.html) · [顺序写入下界](experiments/30/method.md) · [配对差值](experiments/30/effects.csv)

[实验 29　主线程序列化与后台压缩的交集](experiments/29/README.md) · [双线程时间线](experiments/29/overlap.html) · [逐区块配对](experiments/29/matched.csv) · [重复输入复核](experiments/29/repeats.csv)

[实验 28　同一进程内切换写入计时](experiments/28/README.md) · [逐刻配对与随机化检验](experiments/28/crossover.html) · [缺失首笔的检验范围](experiments/28/proof.md) · [观测差异](experiments/28/tests.csv)

[实验 27　关闭 JFR 后的首笔写入与队列反例](experiments/27/README.md) · [逐刻交互图](experiments/27/stream.html) · [阈值上下界](experiments/27/thresholds.csv) · [跨轮队列复核](experiments/27/pressure.csv)

[实验 26　世界元数据的两次文件写入](experiments/26/README.md) · [逐刻交互图](experiments/26/files.html) · [观测扰动](experiments/26/pairs.csv) · [文件事件分段](experiments/26/details.csv)

[实验 25　调色板复用和预压缩该一起开吗](experiments/25/README.md) · [四路交互图](experiments/25/factor.html) · [配对汇总](experiments/25/effects.csv) · [慢刻对照](experiments/25/peers.csv)

[实验 24　连续保存时复用单值调色板](experiments/24/README.md) · [逐组交互图](experiments/24/reuse.html) · [相同输入配对](experiments/24/matched.csv) · [槽满回放](experiments/24/fallback.csv)

[实验 23　一个压缩线程够用吗](experiments/23/README.md) · [三路径对照](experiments/23/threads.html) · [单笔延迟分解](experiments/23/stages.csv) · [慢刻](experiments/23/spikes.csv)

[实验 22　真实服务端的有界预压缩](experiments/22/README.md) · [整刻与收尾对照](experiments/22/mailbox.html) · [逐进程配对](experiments/22/pairs.csv)

[实验 21　并行编码与顺序写入](experiments/21/README.md) · [配对回放与每刻 3,200 个区块的估算](experiments/21/pipeline.html) · [逐组敏感性分析](experiments/21/sensitivity.csv)

[实验 20　固定 20 TPS 下的保存容量](experiments/20/README.md) · [按写入量比较积压](experiments/20/capacity.html) · [区域写入耗时拆分](experiments/20/windows.csv)

[实验 19　连续保存的后台积压](experiments/19/README.md) · [逐批队列曲线](experiments/19/queue.html) · [各进程与档位](experiments/19/windows.csv)

[实验 18　自然区块保存与重载](experiments/18/README.md) · [整刻与后台写入](experiments/18/saves.html) · [输入等价性](experiments/18/matches.csv)

[实验 17　多值段数量能预测并行收益吗](experiments/17/README.md) · [自然地形与合成扫描](experiments/17/terrain.html) · [逐进程配对](experiments/17/pairs.csv)

[实验 16　区块编码该并行还是复用](experiments/16/README.md) · [两类输入与真实保存对照](experiments/16/sections.html) · [进程内配对](experiments/16/pairs.csv)

[实验 15　第 6,000 刻与世界保存](experiments/15/README.md) · [主线程与后台写入](experiments/15/saves.html) · [冷却反例](experiments/15/counterexample/events0.csv)

[实验 14　密集写入值得先分块吗](experiments/14/README.md) · [分块与对照波动交互图](experiments/14/layout.html) · [异常慢刻](experiments/14/spikes.csv)

[实验 13　预约改写与整刻成本](experiments/13/README.md) · [时间轮与扫描交互对照](experiments/13/deadlines.html) · [分进程复核](experiments/13/sensitivity.csv)

[实验 12　自动构造调度反例](experiments/12/README.md) · [反例与实测对照](experiments/12/challenge.html) · [随机阈值的上下界](experiments/12/proof.md)

[实验 11　切换成本与预约维护](experiments/11/README.md) · [在线决策模拟器](experiments/11/switch.html) · [离线最优与竞争分析](experiments/11/theory.md)

[实验 10　规模、负载与调度选择](experiments/10/README.md) · [交互式调度分界图](experiments/10/matrix.html)

[批量输入接入](docs/batch-inputs.md) · [实验 09　批量通知与逐件投料](experiments/09/README.md) · [投料耗时拆分](experiments/09/inputs.html)

[实验 08　唤醒密度与同刻切换](experiments/08/README.md) · [交互式密度曲线](experiments/08/density.html)

[实验 07　分层位图与乱序投料](experiments/07/README.md) · [同步峰值对照表](experiments/07/peaks.html) · [实验 06　按到期刻分桶](experiments/06/README.md) · [实验 05　10 万台逻辑压机](experiments/05/README.md) · [实验 04　批量查询](experiments/04/README.md)

[实验 03　整刻预算与优化优先级](experiments/03/README.md) · [交互式预算计算器](docs/budget.html) · [架构与 JNI 契约](docs/architecture.md) · [实验 02　Java 与 Rust 批处理](experiments/02/README.md) · [实验 01　重复空间查询](experiments/01/docs/round-01.md) · [首轮技术栈提案](experiments/01/docs/tech-stack.md)

## 当前结构

| 目录 | 职责 |
|---|---|
| [chronon-api](chronon-api/src/main/java/dev/chronon/api/) | 独立的固定区域反向索引 |
| [chronon-scheduler](chronon-scheduler/src/main/java/dev/chronon/api/schedule/) | Java 21 单线程逻辑时钟、依赖通知和可取消的到期任务 |
| [examples/press-mod](examples/press-mod/) | 压机接入示例和独立的逐刻对照探针 |
| [chronon-library](chronon-library/src/main/java/dev/chronon/neoforge/) | 面向模组作者的 NeoForge 库，无实验夹具、Mixin 或 JNI |
| [chronon-meter](chronon-meter/) | 手动读取内置 Tick 耗时历史的独立模组，无逐刻回调 |
| [examples/sensor-mod](examples/sensor-mod/) | 只通过正式 jar 接入的示例模组，测试探针单独打包 |
| [chronon-core-java](chronon-core-java/src/main/java/chronon/core/) | 纯 Java 21 的版本索引和批量失效算法 |
| [chronon-core-rust](chronon-core-rust/src/lib.rs) | 纯 Rust 的批量失效算法 |
| [chronon-bridge](chronon-bridge/) | 直接缓冲区、JNI 入口和 Rust 动态库 |
| [chronon-neoforge](chronon-neoforge/src/main/java/chronon/) | MC 1.21.1 / NeoForge 21.1.228 宿主实验夹具 |
| [chronon-benchmarks](chronon-benchmarks/src/main/java/chronon/bench/Compare.java) | 独立回放，逐帧交替计时 |
| [chronon-validation](chronon-validation/) | 核心差分、边界检查与宿主测试 |
| [experiments](experiments/) | 按轮次保留输入、原始结果和结论。01 完整保留迁移前版本，后续开发用根目录模块 |
| [tools](tools/) | 快照、打包、服务端配对、数据验证 |

## 快速验证

以下命令从仓库根目录运行。Windows 实测使用 JDK 21、Gradle 8.8、Rust 1.99.1 的 MSVC 工具链及 Python 3.13。其他平台没有实测。使用 JDK 21 启动 Wrapper，按本机路径调整环境变量。

```powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:JDK21 = $env:JAVA_HOME
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

# 只运行 Java 测试，不加载原生库，也不需要 MC
.\gradlew.bat check

# 编译 Rust 动态库，运行 Rust 单测和带 -Xcheck:jni 的双后端差分
.\gradlew.bat nativeCheck

# 三个独立 JVM 的成对回放，输出到 .local/kernel
.\gradlew.bat :chronon-benchmarks:compare

# 离线校验已归档数据并重建汇总，只依赖 Python
python tools/continuity.py --check
python tools/test_continuity.py
python tools/verify.py
python tools/library_report.py experiments/04/results
python tools/press_report.py experiments/05/results
python tools/press_report.py experiments/06/results
python tools/wake_order.py experiments/06/replay
python tools/press_peaks.py experiments/07/results
python tools/wake_order.py experiments/07/replay
python tools/density_chart.py experiments/08/results
python tools/scan_replay.py experiments/08/replay
python tools/scan_replay.py experiments/08/confirm
python tools/inputs.py experiments/09/results
python tools/matrix_report.py experiments/10/results
python tools/mapping.py experiments/10/control
python tools/pressure.py experiments/10/load
python tools/switch_report.py experiments/11/results
python tools/challenge_report.py experiments/12/results
python tools/deadline_report.py experiments/13/results --wheel experiments/13/wheel
python tools/layout_report.py experiments/14/ticks
python -S tools/save_report.py experiments/15/ticks --counterexample experiments/15/counterexample --files experiments/15/replay --sync experiments/15/sync
python -S tools/section_report.py experiments/16/runs
python -S tools/terrain_report.py experiments/17/runs
python -S tools/natural_report.py experiments/18/runs
python -S tools/queue_report.py experiments/19/runs
python -S tools/capacity_report.py experiments/20/runs
python -S tools/pipeline_report.py experiments/21/runs
python -S tools/mailbox_report.py experiments/22/runs

# 另用 JDK 21 编译压机示例并核对带取消与同刻读取的轨迹
python tools/inputs.py experiments/09/results --trace
```

完整宿主重放见[实验 02](experiments/02/README.md)。研究用 lab 和 probe jar 会构造夹具和自动停止测试服，请只在隔离实例中运行。dist 目录提供库和独立的 Meter 查询模组，不能与同 ID 的 lab 混装。普通 Java 测试和独立回放不会启动游戏。

## 当前范围

库提供主动调用的 Java 批量空间查询与离散事件调度。请只安装一个版本的 Chronon。alpha.5 包含两套接口，历史版本仅为复现实验保留。调度器由模组显式驱动，兼容路径仍可逐刻运行。Rust 原型仍在实验夹具中研究缓存失效。尚未验证真实整合包的整刻收益。

# Beyond Progress · 怎样证明一项已提交的工作还在前进

[第 243 轮](../experiments/243/README.md)两台服最后 128 刻各有 182、184 个 FULL 尚未被包装。**要数同一通道实际给它的选择机会。** 有资格时被别的任务连续超过，与根本没发起下一轮选择，可以有完全相同的 FULL 曲线。有限时间内未获服务也不足以证明无限期饥饿。

## 先分清回执与选择

本地 Java 1.21.1 的 `aqe` 从 `aqd` 取一批，将返回项汇入 [JDK 21 的 allOf](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html#allOf(java.util.concurrent.CompletableFuture...))，再用 [thenAccept](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html#thenAccept(java.util.function.Consumer)) 发起下一轮。前者等所有项完成，后者只在正常完成后运行。原版 `aqe.b(Runnable,bpj)` 先运行任务，再发送回复，最后才返回。回执与区块生成的业务结果是两个观察点。

| 在同一排序器和目标通道内观测到的事 | 还要核对的证据 |
|---|---|
| 提交后没有进队记录 | 消息是否进了别的通道，负责登记的邮箱是否已执行，持有者身份或代数是否已换 |
| 已入队，前批仍在等回复 | 原批所有成员及最后一个未完成项，包含非 FULL。分别计执行器排队、执行和回复 |
| 回复已齐，仍没有下一次选择 | 区分异常完成、尚未挂上续调、已提交选择但未执行、空队列休眠后未唤醒 |
| 发生选择，却没有选中 | 在实际选择瞬间复原合法集合、位置的新旧优先级和同级次序。记落选次数及当时赢家 |

如果最后一项在挂接续调之前就已完成，续调可能在挂接时运行。如果回复同步触发后续动作，包装的返回也可能晚于续调入口。不要用包装返回时刻替代最后回复时刻。跨线程计时间隔重叠时先求并集，不能把并发的长等待相加当成整服收益。

## 四个项目给出的不同边界

- [C2ME 1.21.1 · SchedulingManager](https://github.com/RelativityMC/C2ME-fabric/blob/d06faf730725ac2e5874d694ccb28412eb655328/c2me-base/src/main/java/com/ishland/c2me/base/common/scheduler/SchedulingManager.java#L86-L164) 可先收集票级变化，再给该位置已登记的任务更新优先级、通知调度器。计算取票级与同步加载距离的较小值，距离项只在切比雪夫距离不超过 8 时生效。复算应取实际应用变化的时点。仅看玩家当前位置，可能把尚未生效的变化算进一次选择。
- [Moonrise 1.21.1 · NewChunkHolder](https://github.com/Tuinity/Moonrise/blob/2eae1b1f7318907cd9b6552e59156f6dc619b6cc/src/main/java/ca/spottedleaf/moonrise/patches/chunk_system/scheduling/NewChunkHolder.java#L526-L585) 把自身目标与等它完成的邻居所需优先级合并。有效值改变时可调整生成任务，继续向阻挡当前进度的邻居传播。若高优先级消费者在等低优先级生产者，可以沿真实依赖验证这条策略。若通道根本没选择，单改排序键缺少作用机会。
- [Folia 1.21.4 · 区域线程补丁](https://github.com/PaperMC/Folia/blob/b785bccd6fd270b4897a165772124eef55d58c6c/folia-server/minecraft-patches/features/0001-Region-Threading-Base.patch#L607-L647) 将当前区域的 FULL 状态变更加入本地队列，其他条目按区域分区归组，以 HIGHEST 投递后在目标区域处理。[drainTasks](https://github.com/PaperMC/Folia/blob/b785bccd6fd270b4897a165772124eef55d58c6c/folia-server/minecraft-patches/features/0001-Region-Threading-Base.patch#L2218-L2234) 交替尝试刻任务、区块任务和全局区块工作。这里借鉴按归属和类别计服务次数。它处理的状态变更与本实验的 FULL 转换处于不同阶段，不能套用其时间或服务上限。
- [Lithium 1.21.1 · 漏斗抽取](https://github.com/CaffeineMC/lithium/blob/749edb8e3e2ce48a37e23cd457b97d46671524fb/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/HopperBlockEntityMixin.java#L220-L243) 对比两边库存的修改计数，若已知抽取会失败，仍按比较器跟踪情况重现更新。[设计说明](https://github.com/CaffeineMC/lithium/blob/749edb8e3e2ce48a37e23cd457b97d46671524fb/common/src/main/java/net/caffeinemc/mods/lithium/mixin/block/hopper/README.md#L34-L47)列出最大堆叠数不是二的幂时的限制。[第 235 轮](../experiments/235/README.md)与[第 239 轮](../experiments/239/README.md)显示旧卸载票即便当下不能提交，也能通过队长、轮转和后来撤票影响结果。若只缓存失败布尔值，仍会漏掉这些影响。

## 哪些思想可以迁移

[Linux 6.6 的优先级继承](https://www.kernel.org/doc/html/v6.6/locking/rt-mutex-design.html)沿锁等待关系让持锁者取得等待者的优先级。迁移前要能指出谁能解除等待，以及需求撤销后怎样撤回提升。多项回执汇合时，仅提升其中一个生产者可能完全不改变最晚回执。

[PostgreSQL 17 的 pg_blocking_pids](https://www.postgresql.org/docs/17/functions-info.html) 区分已持有冲突锁的会话和排在前面、同样在等待的冲突请求。[事务锁文档](https://www.postgresql.org/docs/17/explicit-locking.html#LOCKING-DEADLOCKS)还说明没有死锁也可能无限等待。可以分开记录“尚欠哪个回复”和“谁在前面赢得选择”。实际游戏回调未具备事务回滚条件，不能直接中止并重发。

[Adapton，PLDI 2014](https://matthewhammer.org/adapton/adapton-pldi2014.pdf#page=3) 按需求追踪和重算受变化影响的依赖。[Naiad，SOSP 2013](https://sigops.org/s/conferences/sosp/2013/papers/p439-murray.pdf#page=4) 用未结事件及可能的前驱判断哪些通知可安全交付。对 Chronon，取消一个消费者后仍可能欠别的消费者、引用释放、保存和回调。只有把在途请求与潜在后继都纳入，才有依据宣告某一代排空。这种完成判断本身不保证调度器会给出机会。

[SimPy 4.1.1](https://simpy.readthedocs.io/en/4.1.1/topical_guides/time_and_scheduling.html) 用递增事件号区分同一时间的事件。独立重放时给每次登记、重排、回复各自编号，另外保留原始请求身份。单用初次入队号无法恢复反复轮转后的次序。

2026-12-20 核对。源码链接固定到提交，Folia 使用 1.21.4 作机制对照。以上是设计参照与待检验推论，没有移植第三方实现，也未对这些项目跑分。

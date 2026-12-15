# 批量提交机器输入

[alpha.5 库](../dist/chronon-neoforge-1.21.1-0.1.0-alpha.5.jar) · [依赖声明](library.md#添加依赖) · [时钟与生命周期](scheduler.md) · [可编译的压机调用方](../examples/press-mod/src/main/java/example/press/TimedPress.java) · [实测](../experiments/09/README.md)

如果一个控制器已经知道同一批次中哪些机器的输入发生了变化，可以一次性提交通知。这个接口适合**已经完成业务写入、允许合并通知、期间无人观察中间结果**的逻辑。小批次可继续调用 `signal.changed()`。

## 最小接入

在拥有时钟的线程中，按稳定的本地 ID 绑定信号。尽量按机器注册顺序分配连续编号。下例可以直接在 Java 21 方法中运行。

```java
try (var clock = new dev.chronon.api.schedule.TickScheduler()) {
    var a = clock.signal();
    var b = clock.signal();
    var inputs = clock.signalBatch(a, b);  // ID 0 和 1
    int[] stock = new int[2];
    var first = clock.register(t -> {
        System.out.println("A " + stock[0]);
        return dev.chronon.api.schedule.TickScheduler.SLEEP;
    }, a);
    var second = clock.register(t -> {
        System.out.println("B " + stock[1]);
        return dev.chronon.api.schedule.TickScheduler.SLEEP;
    }, b);
    clock.flush();                         // 首次求值
    int[] accepted = {1, 0, 1};           // 业务层已允许的三件投入
    inputs.checkAccess();
    for (int id : accepted) stock[id]++;
    inputs.changed(accepted, 0, accepted.length);
    clock.step();                          // 按注册序依次观察 A 1、B 2
}
```

- `clock.signalBatch(signals)` 复制引用表。表下标就是 ID。一个输入可以唤醒多个订阅者。每次提交读取当前订阅关系。不要暴露调度器内部编号给模组。
- `inputs.checkAccess()` 在业务写入前检查线程、时钟可用性和回调边界。不要在调度回调内部调用批量接口。回调发出的下游通知继续使用原有单信号方法。
- `inputs.changed(ids)` 提交整段数组，也可以用 `inputs.changed(ids, offset, length)`。先检查区间和全部 ID。无效输入抛出异常，本次不会排入任何通知。方法同步完成排队，不持有调用者的数组。回调由 `flush()` 或 `step()` 驱动。
- 调用成功只表示通知已排队。库存写入、取消、事件、副作用和存档仍由调用方负责。相同 ID 发生三次有效投入就应写入三次。合并通知不会替你统计物品，也不会撤销任何写入。

## 哪里必须切开

遇到外部读取、取消决策需要读取前一项结果、存档、装卸机器、修改订阅关系或跨刻，先提交之前已成功的通知。需要看见计算结果时再调用 `clock.flush()`。逐个触发每个必需事件，取消时不要把该 ID 加入成功列表。若已有事件可能在操作内部重入并读取世界，应保留相应的原始执行边界。

压机例子中的 `TimedPress.Inputs.insert` 适合一段已获准的投入。它先验证 ID，按原顺序逐件修改状态，将成功的 ID 写到复用数组，数组满或退出时提交通知。若后面的机器已关闭，之前的成功操作仍会得到通知。该方法不提供跨机器的原子交易。真实模组应在事务提交成功后报告实际变更，失败回滚的操作不得漏报最终可见状态。[随机行为对照](../experiments/09/InputTrace.java)展示了模拟取消与观察边界。

## 内存和回退

每份绑定保留 M 个信号引用和 ceil(M/64) 个 long。假设引用占 4 B，十万信号的常驻数组有效载荷约 403 KiB。示例另有十万台机器的引用表和可复用的 int 数组。释放调用方持有的表引用，关闭机器句柄和时钟。替换信号对象、改变 ID 映射或重新加载机器后，重建表再继续提交。

条目数不超过位图字数时，直接按原顺序通知。更大的批次先标记 ID，再按编号读取当前订阅者。回调仍由调度器按到期刻和注册顺序执行。这个内部选择只是避免小批次扫描长表。只要有逐次观察需求，就在提交前选择逐个通知，不能在同一批业务已经提交后重放写入。

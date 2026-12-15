# 将固定范围查询迁到 Chronon

首个可独立使用的入口是 [EntitySensors](../chronon-library/src/main/java/dev/chronon/neoforge/EntitySensors.java)。适合一台机器的多组探测范围、魔法阵的多个判定区域、同一个控制器统一读取的自动化设施。不同机器原本相互交错读写时，不能简单合并它们的查询。

## 添加依赖

当前实测 Minecraft 1.21.1、NeoForge 21.1.228、Java 21 独立服。将 [库 jar](../dist/chronon-neoforge-1.21.1-0.1.0-alpha.2.jar) 放进开发项目的 libs 目录，在 Gradle Kotlin DSL 的 dependencies 中添加本地依赖。部署时将同一 jar 作为独立模组安装，并在调用方声明依赖。只安装一个版本。库内包含纯 Java 空间索引与[可选调度器](scheduler.md)，无需另装 Rust、JNI、Gradle 或实验包。

```kotlin
dependencies {
    implementation(files("libs/chronon-neoforge-1.21.1-0.1.0-alpha.2.jar"))
}
```

在调用方 META-INF/neoforge.mods.toml 中把 mymod 替换为实际模组 ID。示例采用必需依赖，缺库时由加载器明确报告。若要兼容未安装 Chronon 的实例，把引用 Chronon 类型的代码隔离在可选适配类中，只在确认已加载后调用，其他情况保留原循环。

```toml
[[dependencies.mymod]]
modId="chronon"
type="required"
versionRange="[0.1.0-alpha.2,0.2)"
ordering="AFTER"
side="BOTH"
```

## 两处改动

构造或改变机器范围时，按原查询顺序创建一次计划。每个槽对应一个世界坐标 AABB，支持重复和重叠区域。计划不绑定世界，调用方不用注册生命周期事件，也不用报告实体移动。

```java
import dev.chronon.neoforge.EntitySensors;

var sensors = EntitySensors.of(zones); // List<AABB>，保存为机器的字段
```

在服务端线程的一段只读逻辑内，把多个 `level.getEntities(owner, box, predicate)` 合成一次调用。owner 可传 null 或省略。返回列表按输入顺序排列，槽内保留宿主顺序，同一实体可以出现在多个槽。

```java
var result = sensors.scanReadOnly(level, owner, (slot, e) -> e.isAlive());
var firstZone = result.hits().get(0);
var selectedRoute = result.route();
```

原来的谓词可以直接改写为 `(slot, e) -> original.test(e)`。如果每个槽有不同规则，用 `(slot, e) -> filters.get(slot).test(e)`。完整的可编译调用方见 [DetectorArray.java](../examples/sensor-mod/src/main/java/example/DetectorArray.java)。

## 语义和退出方式

- 仅合并可以连续完成的只读查询。若 A 的结果会立刻传送实体、触发事件或改变 B 的输入，保留 A、写操作、B 三个边界。发生写入后再次扫描会读取新世界，不缓存跨刻实体列表。返回值中的 Entity 是活对象引用。
- 一次合并范围查询后，用两格宽的水平网格反查候选槽，再做三维 AABB 精筛。遍历实体时按宿主顺序追加候选，最后按原槽顺序调用谓词。谓词抛错不会重试。不拦截任何其他模组的调用。
- 单个范围、空范围组、外包围盒任一轴跨度超过 128、网格引用超过 1,048,576、当前维度存在多部件实体，或遇到超出宿主区段扩展假设的候选时，转回逐槽查询。超界候选会先多付一次合并查询的成本。无效或非有限坐标不在接口契约内。
- 若其他模组改写了 getEntities 的排序、访问次数、额外事件或边界语义，或者实体本身读取碰撞箱有副作用，调用者应避免合并。库无法自动判断所有此类改动。可用 `sensors.direct(level, owner, filter)` 强制逐槽调用，或 JVM 参数 `-Dchronon.disableBatch=true` 关闭库内所有批量扫描。两种方法都不会恢复本来插在多个查询之间的写操作。
- 范围分散、查询次数很少、命中极密或实体形状不常规时，额外扫描和结果分配可能更贵。最好按局部空间和因果边界建立多个计划。计划保存固定范围和网格引用，每轮扫描另外分配合并候选和各槽列表。未测试客户端、集成服或其他改写查询路径的模组组合。
- 查询接口只读。库没有全局事件监听、世界写入、自动停服或强制休眠。没有承诺兼容所有模组。正式使用的是 dist 下的库，实验用的 lab 和 probe 不参与分发。

## 重新构建

在项目根目录设置 JDK 21 和现有 NeoForge 服务端路径。构建仅从本机安装读取编译依赖，不启动游戏。已有 .local/libraries 实验依赖时可省略 CHRONON_HOST。

```powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:CHRONON_HOST = (Resolve-Path ../ServerTest).Path
.\gradlew.bat check :chronon-library:export
```

[配对实验与测试步骤](../experiments/04/README.md)记录了独立消费者在真实宿主上对照原查询的结果。

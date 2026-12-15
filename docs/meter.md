# Chronon Meter · 查看最近的服务端 Tick 耗时

[下载独立模组 alpha.1](../dist/chronon-meter-neoforge-1.21.1-0.1.0-alpha.1.jar) · [命令实现](../chronon-meter/src/main/java/dev/chronon/meter/Meter.java) · [统计实现](../chronon-meter/src/main/java/dev/chronon/meter/TickWindow.java)

适用 Minecraft Java 1.21.1、NeoForge 21.1.228 至 21.2 之前的 21.1 系列、Java 21。将一个版本的 Meter 放进实例的 `mods` 目录并重启游戏。单人游戏进入世界后在聊天栏输入 `/chronon`。多人游戏需要服务端安装，控制台输入 `chronon`。仅世界所有者或拥有 2 级及以上命令权限的来源可用。

Meter 可单独使用，不依赖 Chronon 库。它只注册查询命令，不创建方块、实体和存档数据，不启动实验或逐刻采样，不会提升 TPS。退出游戏后移走该 JAR 即可停用。请把实验用 lab 和 probe 留在隔离测试服。

## 怎么看

以下为 21.1.228 隔离服的一次控制台输出，空世界读数仅用于验证命令。

```text
[Chronon] n=100 | ms/tick | mean 0.549 | P50 0.527 | P95 0.957 | P99 1.108 | max 1.501 | >50 ms 0/100
```

- `n` 是服务器内置历史中已有的正耗时样本数，最多 100 个。正常 20 TPS 下满窗口约 5 秒，刚开服可能不足，连续查询可能重叠。
- 以毫秒为单位。mean 是平均值，P50、P95、P99 按耗时从低到高取上整秩。满 100 个样本时 P99 是第二慢的一刻，max 是最慢一刻。`>50 ms` 为超过 20 TPS 单刻预算的次数和样本总数。
- 可以在原地静置和机器运行时各隔几秒读一次，留意平均值与慢刻是否一起升高。短窗口会漏掉低频事件，无法从一行数据判断瓶颈、后台积压或持续容量。

命令只在服务端读取 `MinecraftServer.getTickTimesNanos()`，排序副本，回复调用者。游戏自带计时在部分 Tick 结束事件之前已写入，不能与[实验 14](../experiments/14/README.md)量到方法返回的 wall 列直接比较。数据不包含客户端渲染帧率。输出遵循原版命令和聊天的日志行为。

## 验证

在仓库根目录运行。构建需 JDK 21 及仓库使用的 NeoForge 21.1.228 服务端依赖。第二行使用与实验 13 相同的已接受 EULA 的服务端安装，在临时世界里只放 Meter，验证两次查询后停止该副本。第三行适合本机存在对应启动器 JSON、客户端依赖和映射 JAR 时运行，只编译比对。

```powershell
.\gradlew.bat --offline :chronon-meter:export
python -S tools/meter_smoke.py
python -S tools/check_meter_client.py "$HOME\Desktop\.minecraft\versions\时子计划\时子计划.json"
```

已实测 21.1.228 独立服命令。使用 JDK 21.0.9 和 21.1.268 客户端依赖重编译，两个类文件与发布包逐字节一致。尚未运行客户端、实测单人命令权限或验证第三方模组组合。

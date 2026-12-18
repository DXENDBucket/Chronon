# 138 · 两个独立模组能否跨宿主交换执行到一半的世界

[结果](summary.csv) · [两份原生模组的 SHA-256](runs/manifest.json) · [NeoForge 连续](runs/CNwhole.txt) · [切回原版](runs/CVresume.txt) · [切到 NeoForge](runs/CNresume.txt) · [纯原版复读](runs/inspect.txt)

**同一对 jar 在两个宿主间双向接续成功。第八刻四件成品，重启再交付四件，控制模组没有重复取消。** 交换的是整个关服世界。两段代码同时复用了[136](../136/README.md)的生产和控制 jar。它们分别编译，只依赖宿主公开的操作。第二个宿主使用同签名的库存、命令和保存适配。没有给两个模组各准备一份 NeoForge 专版。

|世界路径|检查点|核对内容|
|---|---|---|
|纯原版建场 → NeoForge 连续执行|16 刻|八件产物、控制状态、每步工作和观察|
|NeoForge → 原版与独立加载器|8 + 8 刻|断电、取消、撤料、临时堵塞后，换宿主继续|
|原版与独立加载器 → NeoForge → 纯原版|8 + 8 刻|反向冷启，再除去所有实验代码复读区域和命令存储|

## 哪些东西需要重写

原版用[独立入口](../127/host/Agent.java)和[库存端口](../131/host/Inventory.java.inc)。NeoForge 21.1.228 只有一个 [FML 适配模组](Bridge.java)，它在独立类加载器中发现两个服务提供者，核验来源和数量，在主线程安装。生产模块用[同名 Java 接口和方法](World.java)读写原生桶、供电、权限命令及命令存储。切换不需要改写世界中的物品格式。每个进程从副本开始，复制后检查摘要。

两宿主入口分别为服务端 Tick 返回处和 ServerTickEvent.Post。比较启用后的生产逻辑刻，重启时允许绝对世界时间不同。逐刻比较进度、取消、完工、读取、检查和批次数，逐次比较观察串。另由 Python 标量模型检查结果，从实际区域和命令存储核验两类状态。只验这一份有固定输入、无其他内容模组的 1.21.1 世界。两个入口相对于第三方回调、保存和网络的细节还可能不同。

Sol 提醒关服可能掩盖第一次保存漏写。三次 NeoForge 进程均在冻结后执行 save-all flush，等屏障返回，先复制实际区域记录和命令存储，再发送 stop。停服前后读取的逻辑库存和两项命令存储一致。[第八刻预停服区块](runs/CNcut-flush.bin)保留四件产物，[进度及闩锁](runs/CNcut-flush.dat)为 524296 和 1。独立宿主侧只检查关服后副本。实际用于迁移的都是关服世界。正常停止后跨宿主读写不保证崩溃恢复。两个模组共享主线程和类加载器，受信任，没有权限隔离、热替换、版本协商或旧模组加载能力。本实验回答同一份 Chronon 程序能否跨适配层运行。没有做跨宿主性能排名。

## 复现

[构建与七个隔离进程](../../tools/bridge138_runs.py) · [等价核验](../../tools/bridge138_report.py) · [篡改测试](../../tools/test_bridge138_report.py)。标签 `experiment-138`。重采需 [127](../127/README.md) 和 [122](../122/method.md) 的本地依赖，JDK 21、1.21.1 官方服务端与映射、同一套 NeoForge 21.1.228 库。所用路径和原始依赖不随仓库发布。

```powershell
python -S -X utf8 tools/bridge138_report.py experiments/138 --output .local/check138
python -S -X utf8 -m unittest discover -s tools -p "test_bridge138*.py"
python -S -X utf8 -u tools/bridge138_runs.py .local/new138/runs --artifacts .local/new138/jars
python -S -X utf8 tools/bridge138_report.py .local/new138 --output .local/new138/results
```

可选参数 `--artifacts` 另存本次实测的四个文件和校验和，供本地检查。原版入口 chronon.jar、NeoForge 适配 chronon-lab.jar 二选一，matrix.jar 和 gate.jar 为两者共同加载的服务提供者。实验要求指定结构和操作脚本。不要把四个文件一起放进玩家 mods 目录。

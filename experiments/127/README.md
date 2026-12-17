# 127 · 在原版独立服务端启动 Chronon 并加载外部模组

**原版 Minecraft 1.21.1 加载了独立编译的 Chronon 压机模组。** 服务端和依赖从本机原版捆绑包取出。运行时没有 NeoForge、FML、Fabric 或预打补丁的服务端。库存、红石、漏斗、保存和重启都经过游戏。原生模组在同一线程上批量管理八台机器。仅用于隔离测试，尚无兼容旧模组、客户端注册或通用加载器协议。

[实测矩阵](summary.csv) · [环境与哈希](runs/manifest.json) · [中途存档](runs/cut.txt) · [重启](runs/resume.txt) · [不中断](runs/whole.txt) · [纯原版复读](runs/inspect.txt)

|运行|宿主|验收|
|---|---|---|
|seed|纯原版|八条线各由上桶经漏斗向中桶送入一件圆石|
|bare / empty|纯原版 / 空 Chronon|均保留 8 件圆石，没有石头产出|
|cut|Chronon + 外部 jar|工作 5 刻后关服，每台进度 5，命令存储为 0x55555555|
|resume|新 JVM 同模组|装入进度。断电 3 刻并取消一次。六台先交付，0 号下一刻重试，1 号最后交付|
|inspect|纯原版重开 resume|区域文件下桶逐槽共 8 件石头，圆石为零，进度清零|
|whole|Chronon + 外部 jar|11 个逻辑刻不中断，与 cut 和 resume 拼接的逐刻电源、进度、取消和产出一致|

## 入口与模型

[构建](../../tools/vanilla127_build.py)校验捆绑包内的服务端与依赖 SHA-256，只在本地提取需要的映射。用 JDK 21 [premain](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html) 在内存中注入 MinecraftServer.tickServer 的唯一正常返回点。[Agent](host/Agent.java) 在 mods 目录扫描 jar，经 [ServiceLoader](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ServiceLoader.html) 加载外部 [TickModule](host/TickModule.java)。只有宿主与游戏依赖在父加载器。压机单独编译，只依赖宿主 jar。测试允许可信模组执行 Java 代码，不提供安全沙箱。依赖 JDK 内部 ASM 和 1.21.1 专有映射，升级须重新核对，入口数量变化会中止测试。

[世界适配](host/World.java)在主线程注册 4 级命令，限定已加载且只使用第 0 槽的普通木桶，处理两种无额外组件的物品。原生[八路压机](mod/LineModule.java)用一个 32 位值承载八个 4 位进度。每刻从实际输入和供电构造掩码，清空缺料通道，进度封顶 8，依序处理到期项。变化时写入原版命令存储 chronon:line 的 phase 长整型。实际检查 [109,072 个输入](runs/scalar.txt)，含相邻通道穷举与固定种子混合输入。去掉饱和检查的负对照错 20,812 次。

这是专用样例。与[125](../125/README.md)的真实 NeoForge 压机不同，输入桶兼作机器，外部投料于测试开始前完成。取消由操作员命令设置一次性标记，无第三方可重入监听器。每个进程需在冻结时执行 chronon_arm 才开始生产，冷启到启用之间世界时间照常变化。只比较启用后的生产逻辑刻。正常关服数据由区域文件和命令存储分别保存，未解决断电时跨文件原子性。这里的验证不提供速度结论。

参考 [FML](https://github.com/neoforged/FancyModLoader) 的发现与扩展点划分，试验只保留标准 SPI 和一处 Tick 接入。Sol 提议用空接线对照和纯原版读回。首次建场时空超平坦配置触发 No key layers，已在生成脚本中显式指定地层，再用全新目录完成七个进程。未复制 Minecraft 源码或上游加载器，未随仓库发布游戏、映射或服务端依赖。

## 复现

[运行器](../../tools/vanilla127_runs.py) · [核验器](../../tools/vanilla127_report.py) · [标量检查](tests/LineCheck.java)。在标签 `experiment-127` 根目录运行。前两行只需 Python 和仓库数据。

```powershell
python -S -X utf8 tools/vanilla127_report.py experiments/127 --output .local/check127
python -S -X utf8 -m unittest discover -s tools -p "test_vanilla127*.py"
python -S -X utf8 tools/vanilla127_runs.py .local/new127/runs
python -S -X utf8 tools/vanilla127_report.py .local/new127 --output .local/new127/results
```

重新采集需要 JDK 21、lab.HOST 中已接受的 eula.txt、[构建脚本顶部](../../tools/vanilla127_build.py)指定的官方 1.21.1 捆绑包与对应服务端映射。沿用本机缓存。实际启动使用回环地址、随机端口、全新临时世界。离线报告核对每份落盘库存、命令存储及行为记录。单独执行 `python -S -X utf8 tools/vanilla127_build.py .local/demo127` 可在新的忽略目录生成 chronon.jar、line.jar 和本地依赖。不要把它们放入 NeoForge 玩家目录。

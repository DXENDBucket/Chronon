# Chronon Loader · 独立服务端与客户端预览

[安装客户端预览](client/README.md)　单独安装 1.21.1-Chronon-Demo9.1，首次资源加载时在游戏窗口内显示[时子沙漏](client/loading.mp4)和真实进度。工坊由下列专用服运行。

**[Demo 9 · 双电源铜管工坊](power/README.md)**　用真实煤和木炭产生可存储电量，控制远端机器的窑炉和切砖机，按配方、库存、供电和红石动态切换。原版 1.21.1 可直接连入。九个原生模组。[原版计划刻替换](../experiments/218/README.md)有独立的实验安装，常规工坊保留原版队列。

**[Demo 8 · 铜管仓库](depot/README.md)**　七个原生模组，原版 Java 1.21.1 连入本机生存工坊。让多条生产线把石砖和深板岩砖存到同一仓位，再由不同端口按类型提货。允许改道、拆管重接、锁住端口和漏斗自动收集。使用[独立安装器](../tools/loader_depot.py)和专用世界。

**[Demo 7 · 铜管制砖网络](network/README.md)**　原版 1.21.1 客户端，六个独立编译的原生模组。用两只木桶和一个金块建造机器，铺设跨区块打蜡铜管，控制进料、出货和红石停机。支持 1,024 个端口。仅供本机测试，使用新的安装目录与专属世界。

**[Demo 6 可搭建的工业工坊](buildable/README.md)**　原版 1.21.1 生存客户端直连，五个原生模组。可搭建、拆卸和改接 64 个端口。支持合流、供电暂停和原版漏斗，正常停服后保存玩家、世界与账本。

[Demo 5 双料制砖工坊](industrial/README.md) 支持真实原料、煤、窑炉、切砖机和跨端口改接。原版 Java 1.21.1 客户端可直接连入本机存档。

旧版可分别运行 [Demo 4 双向工坊](foundry/README.md)、[Demo 3 生存工坊](workshop/README.md)、[Demo 2 创造工坊](live/README.md) 和下文首次原型的脚本化回滚实验。各代使用独立安装和专用世界。

## Demo 1

在原版 Minecraft Java 1.21.1 独立服里载入三个只依赖 Chronon 接口编译的 Java 模组。两套压机共用各自的收货桶，其中一套带原版比较器。每组有两个生产者、一个转运者和 12 件物品。按指定游戏刻停机，再从新 JVM 继续。适用于本仓库隔离实验，不能打开任意存档或运行任意第三方 JAR。

## 启动

已构建的目录可独立启动，只需要 Python 3.11+ 和 Java 21。可将整个目录移动到本机其他位置，若 Java 路径变化，将环境变量 `JDK21` 指向 JDK 根目录。测试平台为 Windows。以下命令假设在安装目录。

~~~powershell
python -S -X utf8 chronon.py --status
python -S -X utf8 chronon.py --until 8
python -S -X utf8 chronon.py --until 9
python -S -X utf8 chronon.py --until 18
python -S -X utf8 chronon.py --inspect
~~~

- 首次 `--status` 显示 null。第一次推进自动开原版服建场、保存，再带 Agent 启动。每次只推进至目标游戏刻，结束时关服。控制台列出模组顺序和每刻的比较器信号。重复当前刻不会执行，拒绝倒退。可直接推进到 18 或分段推进。
- 第 8 刻有借用、转运和宿主读回。第 9 刻监听器取消第二个生产者，已发生的副作用仍保留。第 10 刻比较器升起，输出 1。第 18 刻每组上游剩 0 和 2，收货桶 4，下游 6。`--inspect` 只在完成后可用，临时用无 Agent 的原版服打开最后一代副本，执行查询、保存、复核并输出日志位置。
- 仅在回环地址临时开服，不需要客户端。每代目录在 `states/<id>/`。当前选择见 `current.json`，每份日志在相应目录的 `server.log`。控制器串行启动并校验 SHA-256。不要直接绕过启动器运行 Java、编辑或混合各代文件。每次都会复制世界，占用空间随冷启次数增长，无自动清理。重新体验可安装到另一个新目录。

## 从源码构建

在仓库根目录，使用[实验环境](../README.md)已有的本地材料和已接受 EULA 的测试实例。检查 `CHRONON_HOST`（默认仓库同级 ServerTest）中的 eula.txt。安装命令不会代替用户接受条款。需要本地 `.local/libraries/net/minecraft/server/` 下的 `1.21.1/server-1.21.1.jar` 和 `1.21.1-20240808.144430/server-1.21.1-20240808.144430-mappings.txt`，校验见[第 162 轮清单](../experiments/162/runs/manifest.json)。使用 JDK 21 的 javac、java，默认路径见 [lab.py](../tools/lab.py)。

~~~powershell
python -S -X utf8 tools/loader_demo.py .local/chronon-demo
python -S -X utf8 .local/chronon-demo/chronon.py --until 8
~~~

[安装器](../tools/loader_demo.py)拒绝覆盖已有目录。一次编译宿主，三次独立编译模组，生成 `chronon.jar`、`mods/`、`lib/`、启动参数、带 NBT 读取器的 [chronon.py](runtime/chronon.py)、演示场景和清单。安装后无需仓库、NeoForge、Fabric 或开发工具链。安装目录含游戏、依赖与本地接受记录，请勿随代码分发。

## 模组协议和限制

[入口](src/TickModule.java)有 install 和 endTick。每个可信 JAR 通过 Java SPI 提供一个入口，另含 META-INF/chronon.properties。以下为转运模组。

~~~properties
api=1
id=relay
provider=bridge.Relay
after=alpha
~~~

[Engine](src/Engine.java)先检查提供者和描述文件，after 中的前置 ID 必须存在，多项用逗号分隔。解析时在所有就绪项中选 ID 字典序最小者，拒绝重复 ID、缺失和环，按解析结果实例化、安装和逐刻执行。[Agent](src/Agent.java)通过 JDK 内部 ASM 挂接服务端，依赖当前映射与版本。[World](src/World.java)负责闭合实验场景的访问、作用域检查、事件和提交。模组来源为 [First](../experiments/139/First.java)、[Relay](../experiments/151/Relay.java)、[Second](../experiments/139/Second.java)。这里的原生指直接面向 Chronon 的 Java 模组。

当前安装锁定这三个可信文件和场景，修改后需要重新构建和验证。清单用于发现意外变化，没有提供签名、权限隔离或恶意代码防护。控制器先复制上个已选世界，正常关服后复核磁盘上的库存、阶段、比较器和待执行时刻，才替换指针。失败的副本不参与续跑。保存仍由原版完成。外部网络或文件等副作用不会随世界回滚。详见[八次冷启动和中断实验](../experiments/169/README.md)。

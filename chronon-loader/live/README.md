# Chronon Loader · Demo 2

这是可以反复进出的本机创造服。它使用 Minecraft Java 1.21.1 独立服务端、Java 21 和三个 Chronon 模组，不依赖 NeoForge。初次进入时工坊有两台可交互的机器。

## 进工坊

1. 双击安装目录里的 `Start Chronon.cmd`，等控制台出现 `LIVE ready`。让窗口保持运行。
2. 用原版 **Java 1.21.1** 打开多人游戏，直连 `127.0.0.1:25576`。客户端无需安装模组。服务端只监听本机，使用离线身份。不要做端口转发或把这个实例用于多人公网服。
3. 从出生点旁边的木桶 `4 -60 7` 取出圆石，放在 A 的 **COBBLE IN**。拉杆断电时每 8 个游戏刻把一块圆石加工为石头。看 **STONE OUT** 的数量、比较器和灯。B 已装 16 个圆石，初始通电停机。可以自己加漏斗。
4. 发送 `/chronon demo` 启动 311,296 条双栈逻辑线。再发 `/chronon watch 155648`，给 A 拉杆通电。两次查看 `/chronon line 155648` 与相邻的 `/chronon line 155649`。只有选中线的时钟停住。切换选择会放开旧线，断电后落后的线会在本批结束前做完所有工作。
5. 用 `/chronon` 查看状态。想中途退出，在**服务端控制台**输入 `stop`，等所有维度保存完再启动。客户端退出后服务端仍继续走时。每批完成前再次启动会被拒绝。

|字段|含义|
|---|---|
|physical / veto / mspt|本次启动以来两台实体机器的成功数、取消数及最近至多 100 次 tickServer 的平均毫秒数|
|phase / selected / exceptions|公共时钟、选中编号（从 0 开始）、不同步的线数。公共时钟走满后看 complete 判断收工|
|reserve / supply / hopper / press / product|每条逻辑线的待补原料、上游、漏斗、压机和成品数，合计恒为 64 × 栈数|
|produced / archived|本批和以前已结束批次的虚拟产量，不能取作背包物品|

控制台可用 `chronon start 61440 24` 开新批。原型支持 1 至 1,000,000 条线、每线 1 至 24 栈。物理机器在固定坐标读取两只真实木桶，A 的中心是 `7 -60 4`，B 在 z=10。中心位置的红石信号负责否决。金块是标记，拆掉标记不会注销坐标。未加载时按停机处理。仅加工没有组件修改的普通圆石，保留其他物品。原生批次独立记账，共用拉杆控制，不领取木桶中的物品。

## 从仓库构建

先准备仓库[本地环境](../../README.md)和[独立宿主](../../experiments/162/README.md)使用的本机服务端包、映射、已接受 EULA 的测试环境、Python 3.11+ 和 JDK 21。每次安装使用新目录。

~~~powershell
python -S -X utf8 tools/loader_live.py .local/chronon-live
python -S -X utf8 .local/chronon-live/live.py --prepare
python -S -X utf8 .local/chronon-live/live.py --status
python -S -X utf8 .local/chronon-live/live.py
~~~

首次启动会自动完成可选的 prepare。完成安装后启动仅依赖安装目录、Python 和 Java，换 JDK 可设置 JDK21。可传 `--port 25578` 或 `--scalar`。启动器会重建监听配置、校验安装文件并独占目录。备份时先停服，保存整个 world，包括 data 和 region。若首次生成中断请保留旧目录并换目录安装。禁止用生产存档做试验。

[入口](src/Agent.java)在原版 tickServer 返回前运行[引擎](src/Engine.java)。[模组声明](src/Module.java)由[注册器](src/Registry.java)解析。三个独立 JAR 分别提供机器、联锁、结果检查。只接受随安装构建的可信代码，无沙箱、通用兼容层或热插拔承诺。[真实交互记录](../../experiments/172/README.md)列出了验证范围。

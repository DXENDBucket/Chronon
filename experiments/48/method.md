# 48 · 实验方法与复现

[结果](README.md) · [普通模组](../../examples/line-mod/README.md) · [观察器](LineLab.java) · [构建与运行](../../tools/line48_runs.py) · [离线检查](../../tools/line48_report.py) · [候选回放](../../tools/line48_replay.py)

## 从仓库根目录重算

归档重算使用 Python 标准库，无需安装游戏。以 `experiment-48` 的代码和数据为准。若未来修改样例源码或采集程序，请在独立目录取该版本，保留旧哈希。

```powershell
python -S -X utf8 tools/line48_report.py experiments/48 --output .local/recheck48
python -S -X utf8 -m unittest discover -s tools -p "test_line48*.py" -v
python -S -X utf8 tools/line48_report.py experiments/48 --check experiments/48/runs/continuous.csv

# 故意失败，退出码 1。按恢复后的第 1 条算起，第 13 条在第 38 刻发现放错槽位
python -S -X utf8 tools/line48_report.py experiments/48 --check experiments/48/runs/slot.csv --start 37 --end 38
```

第一条命令检查[清单](runs/manifest.json)、输入、构建材料和原始轨迹，重建 [expected.csv](expected.csv)、[checkpoint.csv](checkpoint.csv)、[summary.csv](summary.csv)、[first.csv](first.csv) 与[交互页](replay.html)。[单测](../../tools/test_line48_report.py)另外比较这些文件的字节、独立重跑的摘要及初版漏报。单独使用 `--check` 只比较传入的 CSV 与指定范围内的模型序列，不能证明数据的来源。

## 独立服实测

采集基线为 `14c20724d6977bd674cea767d4b7304a1cfdefeb` 加本轮源码。Windows 11 构建 26300，Core Ultra 7 255H，16 个逻辑处理器，HotSpot 21.0.9，Minecraft Java 1.21.1，NeoForge 21.1.228。沿用[实验 01 的依赖清单](../01/results/capacity/environment.json)和[初始世界](../01/results/snapshot.zip)。JVM 使用 `-Xms1G -Xmx3G -XX:+UseG1GC -Dfile.encoding=UTF-8`，进程另传脚本首尾刻。只监听回环地址，无玩家，超平坦和平世界，视距和模拟距离 6，原快照强加载 16 个区块。

需要已有且已接受 EULA 的同版本独立服，默认取仓库同级的 `ServerTest`，或以 `CHRONON_HOST` 指定。设置 `JDK21` 指向 JDK 目录，按[根说明](../../README.md)准备环境。已有相同的 `.local/libraries` 可跳过准备。下面的命令只在缺失时复制依赖，不使用来源服的存档和模组。实测时会核查依赖文件哈希，测试实例在 `.local` 下临时创建，使用本地已接受的 EULA。输出目录请用新路径。

```powershell
python -S -X utf8 -c "import sys,shutil; sys.path.insert(0,'tools'); import lab; lab.WORK.mkdir(exist_ok=True); lab.LIB.exists() or shutil.copytree(lab.HOST/'libraries',lab.LIB)"
python -S -X utf8 tools/line48_runs.py .local/new48/runs
python -S -X utf8 tools/line48_report.py .local/new48 --output .local/new48/results
```

[采集程序](../../tools/line48_runs.py)只在临时源码里注入故障，每个进程只装一份内容模组和独立的观察器。检查退出状态、观察器终止标记、保存完成和日志错误。正式组 11 个进程，每次恢复前都重新解包。连续运行 1 至 64 刻，另从同一初始世界跑 1 至 36 刻正常关服，生成[检查点](runs/checkpoint.zip)。从同一检查点跑 37 至 64 刻、四次故障前缀和四次仅删除复电命令的对照。重建存档含新时间戳等信息，跨次核验比较解码内容和行为，不要求不同运行的世界压缩包哈希相同。

### 换一份 jar

```powershell
python -S -X utf8 tools/line48_runs.py .local/new48mod --build-only
python -S -X utf8 tools/line48_replay.py .local/new48mod/stone-line.jar .local/new48-restart
python -S -X utf8 tools/line48_replay.py .local/new48mod/stone-line.jar .local/new48-full --case continuous

# 用临时源码构建出料槽倒序的故障版。只用于隔离实例，回放预期退出码为 1
python -S -X utf8 -c "import sys,pathlib; sys.path.insert(0,'tools'); import line48_runs as h; h.compile_jar(pathlib.Path('.local/new48slot'),'slot')"
python -S -X utf8 tools/line48_replay.py .local/new48slot/stone-line.jar .local/new48-slot-restart
```

观察器按原样例编译。传入的 jar 将在本机执行，只使用可信的本地构建。现有入口要求独立 jar、相同的模组 ID、注册名、`example.line.StonePress` 类与观察器用到的事件、库存和进度接口。结果在输出目录的 CSV 与 `verdict.json`。默认从参考版关服存档恢复，能测旧档读取。连续回放从初始世界开始。二者都不足以验证候选自己写出的新档，迁移实验还要增加候选写入、关服、直接读盘与再加载。引入独立库依赖也需单独固定库文件。

## 观测边界

- 进程启动后前 39 刻不录制。第 40 个 `ServerTickEvent.Pre` 对应脚本首刻。新世界在第 1 刻放置三条线，压机位于 x 为 18、23、28，y 为 5，z 为 20 的位置。都在区块 (1,1)。第 36 刻全部断电，重启阶段没有加工条件，脚本时间排除了关服与重新启动的间隔。
- 每刻先观察三台，再按 [actions.csv](actions.csv) 的行序执行，逐个动作后立即观察。红石块在压机东侧，记录漏斗的启用位。第 30、42 刻同一阶段先读、通电、再读。用一个实际监听器记录尝试、回填、批准或取消、完工。每刻末再观察三台。批准只代表该监听器未取消。取出物计入观察器的 `held`，没有模拟玩家背包。
- 上游分别有 1、3、1 块普通圆石。下游满仓组预装 64 块石头和 26 组泥土。观察器检查物品类型、组件和堆叠上限。`slots` 依次列输入桶、漏斗、压机、输出桶的非空槽，竖线分容器，`0=1` 表示 0 号槽有一个物品。满仓组输出桶的 1 至 26 号槽另核对类型、每槽上限和总计 1,664，三者约束每一槽都满。
- Python 依据初始值和操作推演状态，不调用压机代码。漏斗节奏根据预跑确定，只为此布局建模。第 1、9、17、25 刻先推再拉，所有原料在首次供电前入机。逐条比较完整顺序和字段。每条线的上游、漏斗、机内、输出、暂取五项之和，减初始石头数，应等于投入圆石数。满仓占位物另核对。解析 `region/r.0.0.mca` 的第 33 项，检查 12 个方块实体坐标、类型、逐槽 NBT 以及压机进度，再比对关服前与重启后的状态。
- 先用只比容器合计、进度与事件的旧观察器跑过三个预设故障。第 4 个故障只反转输出槽搜索方向，旧观察器放行。保留[旧版参考摘要](pilot/reference.json)、[漏报摘要](pilot/verdict.json)及[相同的观测](pilot/slot.csv)。正式组重采后，另起三个进程做[参考连续](recheck/continuous.json)、[参考恢复](recheck/resumed.json)与[错槽恢复](recheck/slot.json)。回归测试删除新列来重现旧判据，同时检查同一个错误 jar 在新判据下首次不符的具体位置。

## 尚未覆盖

脚本没有在供电期间继续投料，未验证同刻漏斗与压机的两种实际执行顺序、动态红石源的查询副作用、多人操作、跨区块移交、热卸载、异常关服、断电持久性或多个监听器的相互干扰。预期模型不适用于任意脚本。三条线均来自同一个自制样例，不能外推到第三方内容模组。详细观测会主动读红石和容器，性能采集应另设轻量组。

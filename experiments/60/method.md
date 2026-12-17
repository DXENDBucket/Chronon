# 60 · 在固定布局里分开保存标记和邻居通知

[结果](README.md) · [布局校验](Closed60.java) · [进度改动](Progress60.java) · [邻居](Observer60.java) · [调用计数](Spy60.java) · [行为脚本](../../tools/notify60_contract.py) · [整服](../../tools/notify60_runs.py) · [复算](../../tools/notify60_report.py) · [测试](../../tools/test_notify60_report.py)

## 预设比较

沿用[第 59 轮](../59/method.md)同样的密集布局、默认调度、整服时钟、每档 64 刻预热及 3 个 40 刻正式窗口。公平起见重跑 P，对照 C。3 组顺序 PC、CP、PC。每次 JVM 从原快照扩建至 16,384、32,768、49,152、55,296、61,440 条。两臂内同一套扩建过程，与上一轮的热身历史不同。每条线每档 23 件全部按期交付，实际库存与事件序列按上一轮的规则逐刻核对。

主要看 61,440 条线。计算三组整刻均值差 P 减 C，另把布局检查和释放的全部开销只向 120 个正式 Tick 摊销，再比较一次。保留一次性耗时以免均摊掩盖长尾。若净差三组都正且至少两组把持续落后转为三窗都在预算内，记为这个有限场景的容量改善。严格的期末余额判据另列。关注第 8 刻交付峰值是否也改善。若行为检查失败则不跑速度测试。

## 哪一次调用发生了变化

检查 [StonePress.Machine.advance](../../examples/line-mod/src/main/java/example/line/StonePress.java) 和本机构建字节码。progress++ 之后每台每刻都会 setChanged。库存提交后另外调用一次。只重定向第一个调用。NeoForge 21.1.228 中压机继承的 BlockEntity.setChanged 会先调用 Level.blockEntityChanged，把相关区块标为未保存，然后对非空气块调用 Level.updateNeighbourForOutputSignal。后者遍历六面，向直接邻居调用 onNeighborChange，并可继续查导体后方的 getWeakChanges。可在相同开发环境中用下列命令核对。

```powershell
@'
import sys,subprocess,os
sys.path.insert(0,"tools")
import lab
cp=[lab.WORK/lab.NF/"neoforge-21.1.228-server.jar",*(f for f in lab.LIB.rglob("*.jar") if f.name.endswith(("-srg.jar","-universal.jar")))]
classes=["net.minecraft.world.level."+x for x in ["Level","block.entity.BlockEntity","block.Block","block.BaseEntityBlock","block.HopperBlock","block.BarrelBlock","block.PoweredBlock","block.AirBlock"]]
subprocess.run([lab.BIN/"javap","-p","-c","-classpath",os.pathsep.join(map(str,cp)),*classes,"net.neoforged.neoforge.common.extensions.IBlockExtension"],check=True)
'@ | python -S -X utf8 -
```

## 辅助检查

除预先确定的 40 刻主判据外，另补算[短期告警](alerts.csv)。对每个正式段的 61 个可能起点，考察连续三个互不重叠的 20 刻窗口是否均超 50 ms。起点从零计，空白表示没有触发。另列全部 101 个滑动 20 刻窗口中超预算的个数。20 刻可能包含两次或三次交付。主判据用 40 刻让每个窗口固定包含五次交付。两种指标都不把重叠区间当成独立样本。

只在本实验的隔离世界中，直接相邻的空气、漏斗、木桶、红石块实现均继承空的 onNeighborChange。扩建后检查每个位置、机器对象、相邻方块种类、导体后方方块与 getWeakChanges。必须全部通过，随后同一维度、同一批对象的普通进度只执行 level.blockEntityChanged。库存提交、原始事件顺序、取消处理、红石、漏斗、真实库存与其他 setChanged 未改动。借鉴[第 49 轮邻居可见性试验](../49/README.md)和[第 03 轮关于漏斗通知的边界](../03/README.md)，这次直接计数邻居收到的回调。

**仅用于无玩家、布局封闭的时间段。** 机器身份以 IdentityHashMap 记录，每台一个键和一个共享布尔值，额外空间随机器数增长。清空后表的容量可保留。进入阶段先清除旧许可，布场完毕再检查，结束后释放。未知邻居使整场回退。基准要求每阶段都实际通过，否则中止。此处没有运行中放置或拆方块、修改区块装载状态、换维度或动态监听器。若在已通过检查的区间中途更换邻居，同一个机器对象可能仍被允许跳过通知。在普通世界中尚无可靠失效机制。没有把样例模组、正式库或玩家游戏目录的行为改掉。

## 对照与审计

独立的行为服运行三个版本，各 24 刻。东侧先用红石块，再换成会记录回调的供电方块，最后换回红石块，每段开始前显式结束上次许可并重新检查。P 沿用原路径，C 做布局检查，另一个故意无条件跳过的版本只用于复现行为差异，不参与计时。三者都检查每刻进度、输入、成品、标脏和通知次数。该实验验证保存标记调用，未将其解释为磁盘持久化。

主测不含上述计数。每个候选阶段从检查开始到返回的时长以及最后清理表的时长在计时外另记，写在[整服清单](runs/manifest.json)。[行为清单](contract/manifest.json)固定源码和构建哈希。所有原始 Tick 保留。峰值内存是取样时 Java 堆已用量，主线程分配不含首次布局检查。相关主队列、CPU、GC 和观察边界沿用第 59 轮。以相同输入重跑 P 和 C，分开报告每组窗口、每组端点和每刻时间。单组过线的定义见首节。

## 复现

在标签 `experiment-60` 根目录执行。离线可直接打开[逐刻对照](capacity.html)。图表[模板](../../tools/notify60_view.html)和 CSV 都由同一个脚本从原始数据重建。

```powershell
python -S -X utf8 tools/notify60_report.py experiments/60 --output .local/check60
python -S -X utf8 -m unittest discover -s tools -p "test_notify60*.py" -v
python -S -X utf8 tools/continuity.py --check
```

重跑需[第 48 轮隔离服环境](../48/method.md)。先运行反例和回退测试，再在相同新目录里做高负载实测。禁止在玩家存档上使用此布局假设。

```powershell
python -u -S -X utf8 tools/notify60_contract.py .local/new60/contract
python -u -S -X utf8 tools/notify60_runs.py .local/new60
python -S -X utf8 tools/notify60_report.py .local/new60 --output .local/new60/results
```

# 169 · 可独立启动的 Loader 和 Engine

[安装和使用](../../chronon-loader/README.md) · [八次启动](boots.csv) · [盘面](snapshots.csv) · [逐事件核对结果](ticks.csv) · [原始清单](runs/manifest.json) · [中断](runs/fault.txt) · [重试](runs/cancel.txt)

**同一份安装可以脱离仓库反复运行，三个独立编译的模组在真实 Minecraft 1.21.1 原版独立服里完成交付、取消、转运、保存和恢复。** 第 8 刻有一项尚未触发的比较器更新。新进程完成第 9 刻并刷盘后被终止，控制器选择的仍是第 8 刻。再跑第 9 刻，事件记录逐行相同，剩余延时为 1。第 10 刻信号变为 1。

## 启动边界

- [构建器](../../tools/loader_demo.py)一次生成独立安装目录。JDK 21、G1 1–3 GiB，Windows 11，使用 162 验过的服务端、库和映射。三个模组分别用 javac --release 21 编译，类路径只有 chronon.jar。文件顺序为 beta、relay、alpha。声明顺序要求 alpha → relay → beta。先做[重复、缺失、成环拒绝测试](../../chronon-loader/tests/PlanTest.java)，再按依赖顺序构造、安装和执行。
- 参考 [Java SE 21 ServiceLoader](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ServiceLoader.html) 在创建实例前检查提供者，以及 [Fabric 元数据 schemaVersion 1](https://docs.fabricmc.net/develop/loader/fabric-mod-json) 以描述文件声明入口与依赖。此处 after 是强制的逐刻先后依赖。没有复用其他加载器代码，也没有移植其版本求解器。
- [Agent](../../chronon-loader/src/Agent.java)在游戏推进前冻结，模组安装后显式启动指定长度。两个生产者在同一刻观察和修改共同的收货桶。转运模组借用真实上游库存并改变来源，返回后重新获取输入。两个组中一个有原版比较器。沿用[151 的独立标量模型](../../tools/lease151_report.py)和[162 的逐事件、读盘核对](../../tools/cold162_report.py)。闭合场景的运行期检查、编译及 Java 反射开销都没有拿来声明性能收益。
- 启动时查安装清单、选中版本、世界文件摘要，整个窗口持单写者锁。每次启动复制世界。原版保存、停止、校验 8 桶内容、阶段、比较器和预定任务后，才提交新指针。保留全部目录。参考分支单独从建场根开始，测试器在分支结束后恢复起始选择，常规命令拒绝倒退。

|进程|执行至|选中|每组 A、B、收货、下游|输出|余下延时|
|---|---:|---:|---|---:|---:|
|原版建场|0|0|6、6、0、0|0|无|
|连续参考|18|18|0、2、4、6|1|无|
|首次推进|7|7|4、5、0、3|0|无|
|转运和读取|8|8|4、3、2、3|0|2|
|刷盘后强制终止|9|8|3、3、3、3|0|1|
|重做取消|9|9|3、3、3、3|0|1|
|完成|18|18|0、2、4、6|1|无|
|无 Agent 原版读回副本|18|18|0、2、4、6|1|无|

库存与信号列为该进程实际磁盘内容，包括没有选中的故障副本。所有带模组进程的游戏时间原点相同。重走已完成的 18 不会多启动 JVM。单元测试覆盖错误阶段、错误库存、过期发布、损坏文件、额外模组、错误顺序、延时和中断选择。首次中断测试误将 save-all flush 自身输出的保存完成日志当成关服。修正后从头复跑，八次在保存屏障前都有该行，仅故障进程退出码非零，且屏障后没有关服标记。

## 能得出什么

这是一个受限独立宿主。其进程与第 166 轮大规模 NeoForge 实验分开。未运行玩家客户端、任意第三方模组或任意存档。比较器事件与取消由本例真实交互验证，大规模封闭线尚不接管这种动态监听。原版正常保存仍是必要前提。故障覆盖未发布副本中的 JVM 中断，没有证明断电持久性、文件系统原子性或外部副作用只发生一次。当前代价是每次启动复制世界和完整复核。下一步应把一类规模可变的生产线以独立模组形式放进同一启动协议。

~~~powershell
python -S -X utf8 tools/demo169_report.py experiments/169 --output .local/check169
python -S -X utf8 -m unittest discover -s tools -p "test_demo169*.py"
python -S -X utf8 -u tools/demo169_runs.py .local/new169/runs
python -S -X utf8 tools/demo169_report.py .local/new169 --output .local/new169/results
~~~

# 92 · 无同步资源读取的完整服务端对照

[结果](README.md) · [完整产线与时序](../90/method.md) · [时钟开关](../91/method.md)

独立服 Minecraft 1.21.1、NeoForge 21.1.228、Java 21，Core Ultra 7 255H。与第 90 轮相同的隔离快照、61,440 条真实漏斗线、16 个区块、同相位输入。四对独立进程，PC、CP、CP、PC。P 原始压机与漏斗加观测，C 为第 91 轮候选的同一探针 jar，重用供电与来源绑定，保留实际区块标脏，只有已批准的无观察者布局才跳过部分通知。没有直接改写非空传输。两边都关闭同步系统资源采样。核对计时记录、关闭标志和缺失字段，保留每刻的墙钟、方块实体段、主线程 CPU、分配、堆、主任务队列和完成计数。采集与助手分开，未隔离后台进程，未锁定 CPU 频率或调度。

每线 64 件，t=0 真实吸入，8 送进机器，16 起每八刻同步交付。t=0..8 填充，9..120 预热，121..480 正式，481..520 继续正常生产至清空。原始日志的 t 从 −121 开始，报告用从 0 开始的 step。每刻核验交付、事件顺序摘要和时序，末尾逐槽核验。每进程正式期 2,764,800 件，结余 307,200 件未到期，在收尾按原时刻全部交付。未主动保存，未测第三方模组、玩家、其他世界或集成服。

用 121 与 481 的起点差计算吞吐，含限速等待。单刻墙钟只计 tickServer 工作段。累计时间余额从 0 刻起逐刻加实际工作减去 50 ms，负值归零。九个 40 刻窗都在 2 秒内且末余额不高于预热末才记 strict。cycle_over 和 carry 按每个交付及后七刻计算，含 t=480 后七刻，前者为自身工作超 400 ms 次数，后者为下次开始前余额未清次数。另记八个内部窗口边界的刻间空档。建场和首次投料在第一个时钟之前，候选的认证与绑定、最后撤销均摊 360 刻后列净值。配对正差表示 P 用量较多，进程对为独立比较单位。

[采集](../../tools/off92_runs.py) · [离线复算](../../tools/off92_report.py) · [测试](../../tools/test_off92_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-92` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/off92_report.py experiments/92 --output .local/check92
python -S -X utf8 -m unittest discover -s tools -p "test_off92*.py" -v
python -u -S -X utf8 tools/off92_runs.py .local/new92/runs
python -S -X utf8 tools/off92_report.py .local/new92 --output .local/new92/results
```

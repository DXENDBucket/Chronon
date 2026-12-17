# 91 · 直接计时窗口边界上的资源采样

[结果](README.md) · [共用计时开关](Switch91.java) · [原采样器](../59/Pressure59.java) · [生产负载](../90/method.md)

用户转来一份独立复算，指出第 82、84、87、89 轮的 40 刻边界总有长空档。按各轮清单校验 24 份压缩轨迹，仅取 61,440 条线正式 t=0..119。相邻记录空档 gᵢ = beginᵢ₊₁ − beginᵢ − wallᵢ。下一行 t 为 40 的倍数时分入边界，其余为普通位置。每进程共 119 个间隔，含 2 个内部边界。另核对第 90 轮 6 个进程各 360 个正式刻，含 8 个内部边界。空档包括限速等待、观测、两刻间其他工作和系统抢占。不能仅凭边界相关性指认为某个调用。

## 同一 jar 开关

沿用第 90 轮候选的同一主世界与输入、Java、NeoForge、原版非空取料、通知和供电优化。每进程 61,440 条线各用 64 件完整运行 521 刻，第 121 至 480 刻正式，交付 45 批，每批 61,440 件。每 8 刻交付一次，40 刻边界恰好都是交付刻。测量前固定四对顺序 PC、CP、CP、PC。**两臂都启用第 90 轮的同一套游戏优化**。P 读取 Pressure59 资源计数，C 只留开关外两次相同时钟。phase 名 read 或 idle 在 plan.csv 中选择分支。两臂 jar 相同，离线检查 SHA-256。每刻的主线程 CPU、堆、分配、队列、事件与生产检查不变，终态逐槽验证。

每窗前后两对计时括住完整 reset() 和 finish()，使用与 begin_ns 一致的原点。前者取系统与进程负载、GC 和进程 CPU。后者还取物理内存，并将记录写入内存字符串。原始 ns 字段在 reset 末开始、finish 开头结束，漏掉大部分采样开销。C 不调用这两个方法，关闭指标写 −1，ns 仅覆盖窗口内部。所有结果在最后一刻审计后写文件。第一次初始化的费用在启动窗口内单列，不混入正式样本。

## 空档、吞吐和追赶

- [逐边界](boundaries.csv)只取正式期内部 8 个位置，step=160,200,…,440。检查上窗 finish 与下一窗 reset 全部落在空档内且不重叠，列出各自费用及剩余空档。baseline_median_ns 取同窗之前 4 次同步交付后的空档中位数，控制每八刻一次的尖峰。accounted_pct 是两次调用耗时总和除以空档总和。
- [完整窗口](windows.csv)从每窗首刻开始到下一窗首刻开始，即第 121 到 481 刻开始之间，用整整 360 个间隔计算吞吐。包含第 480 刻之后进入收尾的第九次边界费用。此处与第 90 轮末刻结束截止的跨度不同。wall_ns 为工作，charge_ns 为 2 个采样段，other_ns 是含限速的其余空档。over、charged_over、late 分别比较工作、工作加采样、真实跨度与 2 秒。窗口间可有追赶，不能把包含限速的单窗微小超时直接当作持续积压。
- [节拍](phase.csv)以每个内部边界交付刻开始为零，按第 1 至 40 个后续刻起点相对 50 ms 等间隔的时间差取均值。大于零表示从这个锚点看启动较晚。该指标不引入窗口之前的欠账。先在每个进程内取 8 次平均，再比较配对方向。总产量除以同相位跨度计算 items_sec。pairs 各列均为 P 减 C。
- 这项对照判断组合采样的影响。未逐个隔离 MXBean，未测缓存未命中，未隔绝操作系统调度或其他应用。Java 时钟给出墙钟占用，不能把暂停等同于 CPU 消耗。Sol 协助起草边界分解并检查对照解释。

[交互图](phase.html)用[模板](phase.html.in)和每进程的节拍、边界数据离线生成。曲线是各进程相同偏移的平均值。首个后续刻起点差包含边界交付本身的耗时差。空档中位数单独按所选范围的边界记录计算。

[采集](../../tools/sampler91_runs.py) · [离线复算](../../tools/sampler91_report.py) · [测试](../../tools/test_sampler91_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-91` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/sampler91_report.py experiments/91 --output .local/check91
python -S -X utf8 -m unittest discover -s tools -p "test_sampler91*.py" -v
python -u -S -X utf8 tools/sampler91_runs.py .local/new91/runs
python -S -X utf8 tools/sampler91_report.py .local/new91 --output .local/new91/results
```

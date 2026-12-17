# 69 · 扩建到 63 层生产线

[结果](README.md) · [比较规则](../59/method.md) · [回调试验](../67/README.md) · [组合](../68/method.md)

固定 Minecraft 1.21.1、NeoForge 21.1.228、Java 21 和 16 个预生成强加载区块。无玩家。恢复默认线程调度，不装 JNI。3 组独立进程，顺序 PC、CP、PC。每进程从相同快照开始，原位置和间隔扩建至 55,296、61,440、64,512 条。最后一档 63 层，最高处原料桶 y=317。每档每台输入直接预装 23 件圆石，原料桶空，仍跑真实漏斗。P 只装时钟与审计，C 启用空拉取、进度、供电及完工许可和写入失效处理。原始生产模组 jar 相同。

每档 64 刻预热，120 刻正式，按 40 刻三窗计预算。每八刻同步完工一次。观察原顺序、同刻交付、物品、最终槽、任务队列与保存。C 另查每个拦截次数。三窗耗时均不超 2 秒、正式期末延迟余额不大于期初才计为 within；全超且余额增加计 behind，其余 mixed。再报期末延迟、每档实际起止时间（含限速）、P99 及超 50 ms 的刻。最后一刻恰为完工刻，期末余额单独解读。至少两次持续落后才判该规模触及容量。每档认证、绑定和撤销另外向 C 的 120 正式刻摊销，报告三次净收益和按第 60 轮规则的容量变化，原始窗口不含扩建与发放。不会把有限窗口当作长期吞吐保证。

边界和撤销条件见第 65 和 67 轮。对照包含位图和 Mixin 安装对稳态的影响，未计冷启动和扩建；保存和关服另计，不能推及连续存盘情形。采集期间有轻量脚本编辑，未主动停止其他应用，保留系统与 GC 采样。

[采集](../../tools/frontier69_runs.py) · [离线复算](../../tools/frontier69_report.py) · [测试](../../tools/test_frontier69_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-69` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/frontier69_report.py experiments/69 --output .local/check69
python -S -X utf8 -m unittest discover -s tools -p "test_frontier69*.py" -v
python -u -S -X utf8 tools/frontier69_runs.py .local/new69/runs
python -S -X utf8 tools/frontier69_report.py .local/new69 --output .local/new69/results
```

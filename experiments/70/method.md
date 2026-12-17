# 70 · 同步交付的事件成本

[结果](README.md) · [内核](Events70.java)

独立 Java 21 进程 4 个。按 N=4,096、61,440、122,880 和接收者类型数 1、4 顺序测量。每组 12 块，每块四臂各连续 8 刻，前 4 块预热，后 8 块每臂每进程 64 正式刻。四臂以 0、1、3、2 为序，各加块号和进程号模 4。保留每个预热刻。

每刻有 2N 个不可打乱的输入，依次模拟第 i 台的 Before、Finished，本次没有取消。0 为直接计算顺序摘要，1 为原始整数参数接口，2 使用可供 JVM 消除分配的事件对象，3 将相同事件保留在预分配数组直到下刻。每次只调用一个监听器，fanout 是同一调用点轮换的实现类数。每组内对象方法的计算与内联相同。第 3 臂逐个检查序号、载荷和时间戳。独立程序按有符号 64 位回绕重算每个摘要。

只计派发与摘要，计时外生成输入及保留数组、整理 CSV 和验证。按 100 μs 预算计算每次事件可用时间，同时保留分布、CPU、分配、堆峰值和 50 ms 超时。线程 CPU 计时精度有限。没有在宿主派发真实事件，也没有测库存或保存。实际 JIT 变换未经汇编检查。Sol 分别起草内核与校验程序，统一预热记录后实测。

[采集](../../tools/events70_runs.py) · [离线复算](../../tools/events70_report.py) · [测试](../../tools/test_events70_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-70` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/events70_report.py experiments/70 --output .local/check70
python -S -X utf8 -m unittest discover -s tools -p "test_events70*.py" -v
python -u -S -X utf8 tools/events70_runs.py .local/new70/runs
python -S -X utf8 tools/events70_report.py .local/new70 --output .local/new70/results
```

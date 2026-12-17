# 62 · 高负载下的核心类别和代码路径

[报告](README.md) · [运行器](../../tools/clock62_runs.py) · [复算](../../tools/clock62_report.py) · [测试](../../tools/test_clock62_report.py)

[61](../61/README.md)同一脚本四进程的正式均值从 101.16 降至 58.04 ms。不能用跨进程对比判断处理器类型是否解释了差异。复用[53 的 Rust JNI 桥](../53/cpu.rs)，保留 61 的场景、布局、顺序与计数，改为二乘二同进程对照。P 是默认原路径，Q 是 H 原路径，B 是默认查表命中免通知，C 是 H 查表命中免通知。B 与 61 的含义不同。H 为同缓存域中较高效率类别的可用 CPU 集合，U 为原掩码。只修改隔离服主线程，退出前恢复。每个时间块 16 刻，两次同步交付。4 个 JVM，各 128 刻预热，各臂 64 刻正式样本。

考察 P−Q、B−C 和两种掩码下的免通知收益 P−B、Q−C。若默认路径已在 H 上，默认对 H 可能不具备区分力。记录计时前后主线程的逻辑处理器与线程周期，观察每进程与端点类别。两个端点不能证明中途无迁移，周期计数不折算成耗时。设置掩码、边界取样与静态认证在计时外，迁移后缓存影响仍在计时内。保留所有预热、慢刻、GC 和主队列信息。相同的布局仅适用于[封闭测试场](../60/method.md)。

[采集清单](runs/manifest.json)记录软硬件、拓扑、掩码和源码指纹。离线与实测分别在 `experiment-62` 根目录执行。实测另需[第 53 轮环境](../53/method.md)。

```powershell
python -S -X utf8 tools/clock62_report.py experiments/62 --output .local/check62
python -S -X utf8 -m unittest discover -s tools -p "test_clock62*.py" -v
python -u -S -X utf8 tools/clock62_runs.py .local/new62/runs
python -S -X utf8 tools/clock62_report.py .local/new62 --output .local/new62/results
```

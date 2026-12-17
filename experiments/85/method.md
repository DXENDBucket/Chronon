# 85 · 在生产过程中读取真实区块存档

[结果](README.md) · [服务器探针](Save85.java) · [通知路径](../83/method.md)

三个隔离的新独立服从同一快照开始。每个在第 40 刻安装一条与第 83 轮相同的空机器、上下桶和漏斗，上桶三件。host85 走宿主标脏，fast85 开机器与运输优化，missing85 故意删除进度路径的区块标脏，其他写入保持。这里没有空拉取优化。连续 33 刻记录所有内部库存、冷却、进度和区块脏位。t=0、11、16、23、32 的 Post 事件在主线程调用 saveEverything(true,true,true)，立即复制区域文件，最后一个副本完成后才允许关服。elapsed_ns 只标识这些保存调用，样本不足以比较存盘速度。

保留每个副本的区域哈希和槽 33 的完整压缩记录。离线解出 (1,1) 区块，核对 x=18、z=20、y=4..7 每个实体类型、物品槽、种类、数量、Work 和 TransferCooldown，与内存和独立模型比较。完整区域仅临时留在隔离进程目录。目标是发现标脏丢失，未测断电、跨区块原子性、异步自动保存或重启。Sol 起草探针及读取器，本地调整时序与测试。

[采集](../../tools/persist85_runs.py) · [离线复算](../../tools/persist85_report.py) · [测试](../../tools/test_persist85_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-85` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/persist85_report.py experiments/85 --output .local/check85
python -S -X utf8 -m unittest discover -s tools -p "test_persist85*.py" -v
python -u -S -X utf8 tools/persist85_runs.py .local/new85/runs
python -S -X utf8 tools/persist85_report.py .local/new85 --output .local/new85/results
```

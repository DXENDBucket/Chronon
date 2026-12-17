# 116 · 共同推进到一半能否落成原生存档

监听器在 Before 和 Finished 读取真实输入槽数量，与顺序一起存档。这些外部访问遵循撤销规则，保存时刻在首次交付前。

同一隔离环境，[106](../106/method.md) 的布局缩为一层 1,024 台，每站六件。P 开原版调度与通知，C 直接分派、合并转运、共享相位、输出绑定。同探针、独立服各从原快照启动。启动第 60 刻建场并编号为 0。第 13 刻在刻尾主动执行 saveEverything(true,true,true)，返回后在主线程将隔离世界复制到临时目录（不复制 session.lock）。原进程继续至第 40 刻后正常关服。停服补写不进入已捕获副本。

记录[逐台状态和事件顺序](Bench49.java)，触发保存前后同一游戏刻未推进。独立读取两个临时副本的目标 16 个实际区域记录，核验全部 4,096 个方块实体的 ID、槽位、进度和冷却。只存两组目标压缩记录和散列，不提交整个世界目录。计时只描述一次主动保存，不比较性能，也不保证崩溃恢复。全目录复制在本测试中使用，与任意世界的在线备份一致性分开。

在同一次采集里，从 C 的同一份副本再各冷启动一次 P 和 C，读取第一刻入口状态并再运行 27 刻。每次启动前验证完整目录内容哈希，重启顺序问题单独研究。Sol 提供原进程跨保存继续演算的对照建议。

[采集](../../tools/refill116_runs.py) · [离线复算](../../tools/refill116_report.py) · [测试](../../tools/test_refill116_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-116` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/refill116_report.py experiments/116 --output .local/check116
python -S -X utf8 -m unittest discover -s tools -p "test_refill116*.py" -v
python -u -S -X utf8 tools/refill116_runs.py .local/new116/runs
python -S -X utf8 tools/refill116_report.py .local/new116 --output .local/new116/results
```

# 57 · 追踪一个木桶从新建到所有格都被用过

[报告](README.md) · [候选](Guard57.java) · [计数](Count57.java) · [驱动](Probe57.java) · [构建](../../tools/bits57_runs.py) · [校验](../../tools/bits57_report.py) · [测试](../../tools/test_bits57_report.py) · [清单](runs/manifest.json)

沿用[第 56 轮的列表、失效与边界](../56/method.md)。新检查逐次取最低置位，按索引顺序读取该栈的当前 isEmpty。遇到有货立即回退，全部为空才返回 false，检查不会清位。该过程只用于已验证的原版桶、包装器和同线程调用。没有全局缓存或滞后失效。未知列表不尝试。

从同一快照启动 5 个隔离 JVM。前三个在第 41 刻 Pre 用上锁的真实漏斗和原版木桶调用宿主抽取钩子。每个进程的三只桶分别按正序、倒序和 (13 × d) mod 27 的顺序使用新槽，d 从 1 到 27。每增加一格，放入一件、取走、再查空。然后分别在使用过的最低与最高槽复用刚才取空后留下的对象，原地加一、取走、再查空。每次成功后清空目的端，避免容量干扰。各自含最初和整表清空后的两次检查。三种路径都测 InvWrapper.extractItem 的模拟、提交、槽位顺序，所有候选重读与提前返回另计。每次前后全扫描核对库存、组件和引用掩码。同步核查 243 次提交、162 次原地增长。离线模型逐行独立生成全部字段。

第四次运行复用[第 56 轮](../56/README.md)全部用例，唯一预计变化是 zero 从保守回退变为提前返回。第五次在没有计数的候选上核对[第 54 轮](../54/README.md)的冻结字节。每种处理仅一份确定性轨迹，不提供概率或耗时估计。原版整刻仍需额外对照。

在 `experiment-57` 根目录离线复算。

```powershell
python -S -X utf8 tools/bits57_report.py experiments/57 --output .local/check57
python -S -X utf8 -m unittest discover -s tools -p "test_bits57*.py" -v
python -S -X utf8 tools/continuity.py --check
```

重跑另需[隔离服环境](../48/method.md)。

```powershell
python -u -S -X utf8 tools/bits57_runs.py .local/new57/runs
python -S -X utf8 tools/bits57_report.py .local/new57 --output .local/new57/results
```

# 114 · 只让失配区域退出共同计算

在[112 的两种相位扰动](../112/method.md)各做三对独立进程，顺序 CP、PC、CP，第二组反转两个模式的先后。P 的 jar 核对与第 112 轮相同。C 使用[113](../113/method.md)的 512 个连续站点一组，120 个活动组占 120 字节，按编译期 64,512 站容量实际分配 126 字节相位数组，另有对象头、对齐与常数计数。直接访问新栈时仍保守清掉所有组的资格。

运行期只依赖本组实际转运与撤销记录。独立校验预期的共同推进组数、每个未覆盖站点的真实方法数、能力命中和重新标脏次数。每次正式期 360 刻，45 个周期。相位本身与同步原场景不同，结果只允许同种初态配对。正差是 C 更省。

[采集](../../tools/load114_runs.py) · [离线复算](../../tools/load114_report.py) · [测试](../../tools/test_load114_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-114` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/load114_report.py experiments/114 --output .local/check114
python -S -X utf8 -m unittest discover -s tools -p "test_load114*.py" -v
python -u -S -X utf8 tools/load114_runs.py .local/new114/runs
python -S -X utf8 tools/load114_report.py .local/new114 --output .local/new114/results
```

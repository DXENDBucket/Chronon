# 81 · 保持水平范围，向下扩建

[结果](README.md) · [上次容量定义](../69/method.md)

三组 PC、CP、PC 独立进程，基线只加观察，候选开启第 69 轮同一组合。每个进程从相同 16 个强加载区块快照开始，预装每档每台 23 件，没有从桶搬入的负载。使用剩余的建造高度，把第一层压机从 y=5 下移至 −58，层距 5，最后一层压机坐标 317，原料桶到 319。依次跑 60、70、76 层。新布局下 61,440 台也是一次独立的新输入。审计重算包含负高度的打包顺序。仍使用相同的原始生产模组和时钟、64 刻预热与三段各 40 刻窗口和期末余额规则。末次交付后没有下一周期，恢复表只统计每档前 14 个正式交付点。

主判断使用第 59 轮严格条件与第 69 轮恢复口径。先看候选哪一档重复持续落后，若没触及只报告已测范围。按 120 正式刻单独扣除认证、绑定、撤销。服务器默认调度，测量期间有轻量编辑与版本管理。未施加超过原配置的堆或线程参数。

[采集](../../tools/stack81_runs.py) · [离线复算](../../tools/stack81_report.py) · [测试](../../tools/test_stack81_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-81` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/stack81_report.py experiments/81 --output .local/check81
python -S -X utf8 -m unittest discover -s tools -p "test_stack81*.py" -v
python -u -S -X utf8 tools/stack81_runs.py .local/new81/runs
python -S -X utf8 tools/stack81_report.py .local/new81 --output .local/new81/results
```

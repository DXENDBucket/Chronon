# 79 · 平坦循环的对照

[结果](README.md) · [基准](Shape79.java)

沿用[第 76 轮](../76/method.md)相同输入、初始化、宽 256 机器、摘要和审计。形状试验三臂分别是计时主方法中的平坦循环、独立 scan 方法中的相同平坦循环、宽 256 的分组方法。主方法删除不适用的干预逻辑。独立方法把两个结果写入复用的样本对象，调用方取回，其他差异见源码。每组四个独立进程，六个预热块后六块正式，三种实现六种顺序轮换，每格 768 样本。每块最终检查两个独立数组及分组状态。观察无压缩机会的后两种初态。未强制内联或禁止内联，没有捕获汇编、JIT 日志或硬件计数，不能据此诊断具体编译原因。

[采集](../../tools/shape79_runs.py) · [离线复算](../../tools/shape79_report.py) · [测试](../../tools/test_shape79_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-79` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/shape79_report.py experiments/79 --output .local/check79
python -S -X utf8 -m unittest discover -s tools -p "test_shape79*.py" -v
python -u -S -X utf8 tools/shape79_runs.py .local/new79/runs
python -S -X utf8 tools/shape79_report.py .local/new79 --output .local/new79/results
```

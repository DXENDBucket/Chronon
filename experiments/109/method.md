# 109 · 保存入口和写入清空隔了多久

[结果](README.md) · [输入](../../tools/native109_runs.py) · [分析](../../tools/native109_report.py) · [测试](../../tools/test_native109_report.py)

重放[108](../108/method.md)的两次自然保存，按实际进入 saveEverything 的 step 定位。区分触发与区块编码、写入请求、完成和预算恢复。

正式从 121 开始，取完整 40 刻窗至不含 12,281。保存前 80 刻和从触发起 80 刻均覆盖十个周期，以两端同相位刻起点差计跨度。逐刻从暖机累积 max(0, 上刻余额 + 工作 − 50 ms)。触发前一刻末的未完成数和触发刻新请求分列。只在所有已观测写入回调和工作余额同时清零时报告首次恢复。发现恢复后又有新的请求仍保留整个前后窗。在采样点间发生且已完成的请求可见总数，缺少其峰值和写入身份。没有强制刷新或物理持久化保证。Sol 提供恢复时间算法初稿，本地补充同相位跨度和未恢复反例。

在标签 `experiment-109` 根目录离线复算。环境和原始轨迹继承自文中所列采集，未重启宿主。

```powershell
python -S -X utf8 tools/native109_report.py experiments/109 --output .local/check109
python -S -X utf8 -m unittest discover -s tools -p "test_native109*.py" -v
```

# 82 · 从最上方的桶连续供料

[结果](README.md) · [第 69 轮对照](../69/method.md)

恢复第 69 轮的起始高度 y=5，16,384 和 61,440 条线。每个进程两档，三对独立进程按 PC、CP、PC 交替。其余布局、时钟、供电和认证不变。机器开始时空载，所有 23 件圆石放在自己的原料桶。要求漏斗按自然顺序 t=0 吸入，t=8 推送首件，t=9 压机首次推进，t=16 首次完工，直到 t=192 交付 23 件。每一刻都验证期望事件数、顺序及计时，终态查槽。候选单独核对供电查询、进度通知、每次机器入料的额外标脏转发次数、成品标脏和空拉取。未单独记录每个槽的中间数量。

单列 t=0..8 启动，之后 64 刻预热。正式三窗每窗 40 刻，每条线每窗 5 件。每档共 193 刻，正式从 t=73 开始，按第 69 轮同一口径计算余额。在 15 个正式完工刻中，13 个仍有真实搬运，最后两个另列，避免把清空原料时的费用混入常规搬运。检查与撤销另按 120 刻摊销。各规模的三窗均值和尾部单独看。两个规模均为独立服，未模拟玩家、存盘、生成或内容整合包。

[采集](../../tools/supply82_runs.py) · [离线复算](../../tools/supply82_report.py) · [测试](../../tools/test_supply82_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-82` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/supply82_report.py experiments/82 --output .local/check82
python -S -X utf8 -m unittest discover -s tools -p "test_supply82*.py" -v
python -u -S -X utf8 tools/supply82_runs.py .local/new82/runs
python -S -X utf8 tools/supply82_report.py .local/new82 --output .local/new82/results
```

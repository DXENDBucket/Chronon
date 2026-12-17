# 76 · 等量机器的状态排列

[结果](README.md) · [共同基准](Stripe76.java) · [压缩实现](../75/Packed75.java)

独立 Java 21 进程 4 个，先测 61,440 台再测 122,880 台。每台有电、16 件输入，零输出，双方干净。场景 0 初始进度都为零；1 至 3 按每段 256、8、1 台轮换进度 0..7。每台在 32 刻内交付 4 次。臂 0 是连续 int 数组，1 和 2 用同样的状态编码及转移函数，每 8、256 台为一组。后两臂初始化按槽设置再合并。全等组可按第 75 轮合并纯摘要，没有独立可变的外部监听器。不得用于普通 NeoForge 回调。

每个场景 12 块，三臂六种顺序依次轮换，按进程错开，前六块预热。每块每臂 32 个样本，共 768 个正式刻每格。逐刻计量编辑、推进、交付与纯摘要；每块核对所有刻的产量、顺序摘要、编辑读值以及每个期末打包状态。建表含初态填充，单列纳秒和分配，另向各臂 32 刻摊销。配对正值代表后者快。四进程同向再优先。记录每块期末展开组数和累计变化次数。Sol 起草采集与复算，本地修正进程轮换和编译后运行。

[采集](../../tools/stripe76_runs.py) · [离线复算](../../tools/stripe76_report.py) · [测试](../../tools/test_stripe76_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-76` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/stripe76_report.py experiments/76 --output .local/check76
python -S -X utf8 -m unittest discover -s tools -p "test_stripe76*.py" -v
python -u -S -X utf8 tools/stripe76_runs.py .local/new76/runs
python -S -X utf8 tools/stripe76_report.py .local/new76 --output .local/new76/results
```

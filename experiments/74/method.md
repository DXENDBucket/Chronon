# 74 · 只改变已知纯监听器的实现

[结果](README.md) · [Java](Affine74.java)

独立内核，输入为已判定成功交付的位图。每个置位 i 顺序执行两次 h ← 31h + i，初值 1+t，按 64 位整数回绕。没有其他观察、异常、取消、重入或写入。结果是唯一的可见副作用。臂 0 按置位顺序枚举；1 每个非空字节查表；2 全字 64 位均置位则一次变换，最多 8 位置位逐个算，其他用字节表。输入位图本身的生成在外。与第 70 轮的输入载荷不同。

对基址 x 和按顺序选中的偏移 d，初始 (m,a,s)=(1,0,0)。每一步更新为 (31m,31a+d,31s+1)。直接代入可得新 h = mh+a+sx。每个偏移执行两步。三组 256 项 long 及全字的三项系数合计有效载荷 6,168 B。除计时外逐模板检查 6 种初值和 7 种基址。Python 按各次真实位图独立重算，包括溢出。一次建表在各行重复记录。同一 JVM 用同一张表。

4 进程，各按 N=4,096、61,440、122,880，场景 0 到 4 运行。每组连续 12 块，六种三臂排列依次轮换并按进程错开，前六块预热。每块每臂 32 次，每格共 768 个正式样本。场景依次为全空、每字 1 位、每字 8 位均匀、每八字中一个整字、全满。非满非空场景按刻改变位置。核对原输入、摘要、分配、时间和进程配对。只比较相同行，四进程同方向才优先。Sol 分别起草计时和复算，本地统一表构建周期并执行。

[采集](../../tools/affine74_runs.py) · [离线复算](../../tools/affine74_report.py) · [测试](../../tools/test_affine74_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-74` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/affine74_report.py experiments/74 --output .local/check74
python -S -X utf8 -m unittest discover -s tools -p "test_affine74*.py" -v
python -u -S -X utf8 tools/affine74_runs.py .local/new74/runs
python -S -X utf8 tools/affine74_report.py .local/new74 --output .local/new74/results
```

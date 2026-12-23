# 324 · 拒绝的砖和放成的砖都要留在原处

[预案](Plan.md) · [清单](runs/manifest.json) · [站点](site.csv) · [两次保存](restart.csv) · [输入时机](click.csv) · [库存](stock.csv) · [四份保护回执](guard.csv)

从 323 第一对已关服世界的副本启动两台常规工厂服。撤下数组队列、生成追踪、提前刷新和轮换驱动，保留 [320](../320/WalkTrace.java) 的只读输入观察。两名生存玩家重连，核对七站，再在末站步行并建设。

**A1 首站的空位完整保留，原背包多出的一块也还在。** 323 的 1BM 在首次用物时尚未确认位置修正。第一次保存的 X=32 站位图为 2，只放成次圈的砖。重开时按原位置检查，第二次保存仍为 2。A0 对应位置两次都是 3。未把拒绝的用物重放。

|世界|原建筑|原背包|另给副手|再次保存的建筑|用物入口到主线程|
|---|---:|---:|---:|---:|---:|
|A0，原 0BM|14|14|1|15|40.5 μs|
|A1，原 1BM|13|15|1|14|24.5 μs|

复用 320 的隔离脚本。七次传送验站后停止传送，副手单给一块砖，真实客户端走到 Z=17.723，折返至 6.526。各 133 个输入样本，跨界两次，最大每步 0.216 格，右击一次。两次均在服务器等待下一刻期间入队和执行。末站 X=224 的占用位图都是 3 → 11。原背包和模式未动，工厂账本和实物每服 40,960 件。对照原玩家文件和账本指纹、运行时状态以及新保存的区块。验证仅覆盖首对和这两次本地动作。

## 复核与重开

离线只用第一条。重采需要 [323](../323/README.md) 的完整停服世界，保留 cache/stopped 和同级 results-cache，客户端参数沿用 318。

```powershell
python -S -X utf8 tools/walk324_report.py experiments/324 --output .local/check324
```

```powershell
python -S -X utf8 -u tools/walk324_runs.py .local/a324/runs .local/a324-cache $mc $jar $version .local/a323/cache --port 25324
python -S -X utf8 tools/walk324_report.py .local/a324 --ref .local/a323/results-cache --output .local/a324/tables
```

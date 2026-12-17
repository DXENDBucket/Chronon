# 100 · 同一漏斗的推出和吸入一起处理

沿用[第 99 轮](../99/method.md)行为探针与场景。两臂同 jar，保留 [97](../97/method.md) 绑定。P 走宿主循环和普通传输，C 逐对执行，在真实机器更新之后才尝试 [Delta100](Delta100.java)。直接检查准入后一次执行冷却、推出、吸入和标脏。用 [Clock100](Clock100.java) 和 [接口](Pipe100.java) 接入原版时钟。保留真实容器、removeItem 分裂和所有 setChanged 次序。

仅在固定提供者、压机顶面无能力、精确上桶绑定、向下启用漏斗冷却 1、压机空、漏斗首槽单件、来源首槽有货、无战利品和无组件圆石时允许。跳过没有副作用的模拟抽取副本、临时回滚副本和满槽扫描。启动扫描计入首刻或认证。写入前失败交还原方法。写入后不重试，任何资格异常终止试验。Sol 提出保留别名语义，用第 99 轮实际持有旧引用的观察做差分。

比较 41 刻的事件、时序、冷却、库存和抽取别名，核对 0 号第 8 刻的三个标脏点。只允许调用者类别、直接执行次数和特化次数不同。第 16 刻有取消、跨机移料和中途撤销。未测试可重入容器、异步访问或第三方钩子。

[采集](../../tools/delta100_runs.py) · [离线复算](../../tools/delta100_report.py) · [测试](../../tools/test_delta100_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-100` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/delta100_report.py experiments/100 --output .local/check100
python -S -X utf8 -m unittest discover -s tools -p "test_delta100*.py" -v
python -u -S -X utf8 tools/delta100_runs.py .local/new100/runs
python -S -X utf8 tools/delta100_report.py .local/new100 --output .local/new100/results
```

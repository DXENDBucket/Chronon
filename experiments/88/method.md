# 88 · 非空原料桶拉取和标脏时刻的库存

[结果](README.md) · [取料实现](Extract88.java) · [原版物品钩子及 Lithium 对照](../65/method.md)

复用第 83 轮三段场景、运输实例优化及第 65 轮绑定和空拉取。沿用 1.21.1、NeoForge 21.1.228 和 Java 21，在本地用 javap -p -c 核对 VanillaInventoryCodeHooks 的 extractHook 内部循环和 InvWrapper.extractItem 的模拟、实际取件路径。试验仅在无第三方内容、常驻且固定能力的单线程封闭布局。来源精确为指向同一原版桶的向下 InvWrapper，绑定时确认，运行期重验代次、世界、移除和战利品状态。只对槽零 1 至 64 件无组件圆石、漏斗槽零空且试取单件可放行的情形直接执行原容器操作。复用令牌与来源引用。未知在写前退回，写入后不得再试。没有处理能力动态替换。

ref88 走原始非空取料路径。pull88 在 suckInItems 开头尝试专用分支。late88 将第二次来源标脏移动到写漏斗之后。第二段 t=40 放在槽 26，t=48 在采样开始前把两件剩余物品移回槽零。t=56 在 Before 撤销。第三段预装邻居。每段必须全部交付。

每次进入 Level.blockEntityChanged，在探针里读出来源总量、漏斗总量、冷却。每次编码为四位十进制，首位 2 代表来源，1 代表漏斗，余三位依次记录上述三个值。按调用顺序拼接成 trace，最多 4 项。逐刻用独立模型验证，包括邻居可见输出、库存、冷却和完成时刻。Sol 提议记录每次调用的读数并起草取料分支。

[采集](../../tools/stages88_runs.py) · [离线复算](../../tools/stages88_report.py) · [测试](../../tools/test_stages88_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-88` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/stages88_report.py experiments/88 --output .local/check88
python -S -X utf8 -m unittest discover -s tools -p "test_stages88*.py" -v
python -u -S -X utf8 tools/stages88_runs.py .local/new88/runs
python -S -X utf8 tools/stages88_report.py .local/new88 --output .local/new88/results
```

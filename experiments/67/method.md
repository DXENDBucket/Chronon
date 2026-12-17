# 67 · 条件成立的时间范围

[结果](README.md) · [观察器](Observer67.java) · [认证](Epoch67.java) · [改块前撤销](Watch67.java) · [压机](Machine67.java) · [对象字段与标脏](Tag67.java)

在同一隔离服快照的真实机器上跑三个版本。基线保留观察字段和失效计数，关闭优化。候选在[第 60 轮](../60/method.md)邻域验证上要求东邻红石块、正常供电、下桶精确类型、桶上方是该机器且其他五面空气。检查成功后才公布这一代标记。每个方块实体一个额外引用，许可只写入压机和成品桶。先保留原检查临时表空间，之后清空。无逐刻重建。检查失败或撤销后都走宿主。对照故意缺失 Watch67。

在本地 1.21.1 字节码中，RandomizableContainerBlockEntity.setItem 委托 BaseContainerBlockEntity.setItem，后者调用 setChanged。压机还显式调用了一次成品桶的 setChanged，所以完工有两次桶标脏。BlockEntity.setChanged() 对这两类对象在此布局依次标脏和通知。候选保留各次 Level.blockEntityChanged。每次调用独立查许可，包括 Before 后的电力复验。探针另计收到的邻居回调，独立模型逐刻核对两个库存总量、普通物品和进度。

只支持当前线程的封闭已加载区域，登记完成前不允许重入。覆盖经过 Level.setBlock 四参数实现的变更。在该世界最低机器下三格及以上任何写入尝试都会在入口整批撤销，低处无法直接触及已认证邻域。未覆盖绕过该方法的区块写、区块卸载、直接替换实体或改写原版通知的第三方代码。只在边界重建。候选通过该脚本不代表开放世界安全。Sol 起草观察器和模型，按本机字节码与真实三条记录核对。本轮测行为，未测速度。

[采集](../../tools/epoch67_runs.py) · [离线复算](../../tools/epoch67_report.py) · [测试](../../tools/test_epoch67_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-67` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/epoch67_report.py experiments/67 --output .local/check67
python -S -X utf8 -m unittest discover -s tools -p "test_epoch67*.py" -v
python -u -S -X utf8 tools/epoch67_runs.py .local/new67/runs
python -S -X utf8 tools/epoch67_report.py .local/new67 --output .local/new67/results
```

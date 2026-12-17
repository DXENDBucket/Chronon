# 83 · 运输链上的标脏和通知能分开吗

[结果](README.md) · [许可](Flow83.java) · [三段模型](Observer83.java)

Minecraft 1.21.1 NeoForge 21.1.228。继承[第 67 轮](../67/method.md)封闭布局、证书和四参数 Level.setBlock 写入前撤销。原版漏斗向下插入同一台压机，来源精确为原版桶。额外要求漏斗和上桶各四面与桶上方均为空气、垂直方向无可触发的弱更新。两级令牌共用既有字段，各自只签对应对象。旧代次清空时同时撤销运输资格。保留所有物品能力调用和自然冷却，未安装空桶捷径。只在实例 setChanged 入口替换已授权的无观察者通知，静态调用仍走宿主。没有赋予任何动态模组资格。

同一快照三个进程，各 121 刻。observe83 只开此前机器与成品优化，flow83 额外启用运输资格，stale83 故意删除写入拦截。相对 t=0、40、80 各向上桶投三件，要求三段都完成交付，输出累计。首次无观察者。第二段在 t=56 的 Before 内把漏斗及来源桶东侧换成记录通知的邻居。第三段预先给上桶安装观察者，检查拒绝资格。不对观察者提供电力。硬断言每刻漏斗最后更新时间、物品种类和组件，离线按初始条件推算冷却、交付、库存、进度及撤销。标脏绝对次数用独立基线核对，另看真实回调。Sol 起草探针，本地延长为每段三件以便在写入当刻同步发生推送和吸入。

[采集](../../tools/flow83_runs.py) · [离线复算](../../tools/flow83_report.py) · [测试](../../tools/test_flow83_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-83` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/flow83_report.py experiments/83 --output .local/check83
python -S -X utf8 -m unittest discover -s tools -p "test_flow83*.py" -v
python -u -S -X utf8 tools/flow83_runs.py .local/new83/runs
python -S -X utf8 tools/flow83_report.py .local/new83 --output .local/new83/results
```

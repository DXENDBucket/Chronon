# 118 · 可以跳过桶里已经填满的前缀吗

[108](../108/method.md)后段交付明显变慢。压机在 Before 前后各从槽 0 扫到第一个可用槽。1,024 站点每台预放连续 23 栈满石头，使用[116](../116/method.md)逐台行为夹具，保留第 13 刻主动保存，移除副本抓取。三个独立服同 jar。P 全扫描，C 在[原生新栈交接](Prefix118.java)时记录已证明未暴露的满槽，X 故意忽略读取时的失效。未修改已发布项目。

每个库存的[跟踪列表](../../tools/reload118_runs.py)多一个 27 位掩码和一个编码标记。只有夹具预填或压机输出 new 出的无组件石头满栈，在真实放入、核验同一引用和容量后才授权。更换槽、清空与加载重建均撤销。读取交出可变引用前清掉该位，后续重扫不会重新授权旧栈。保留写入的真实库存和标脏，仍分别执行两次 room。[保存](Slots118.java)只在固定普通物品且无回调的原版编码期间豁免，测试审计同样只读。其他物品编码插件和可能外借列表的容器不准入。失去布局许可或桶身份时回到原判定。

第 16 刻依次考察原地取走、保留引用待第 24 刻取走、取消后再尝试、调用者装入并保留的栈、整槽取走，另测试槽 23 从 63 件达到 64 后能否扩展前缀。检查每站守恒和具体落槽。Sol 提供持有外部引用与加载替换列表的反例。

[采集](../../tools/reload118_runs.py) · [离线复算](../../tools/reload118_report.py) · [测试](../../tools/test_reload118_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-118` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/reload118_report.py experiments/118 --output .local/check118
python -S -X utf8 -m unittest discover -s tools -p "test_reload118*.py" -v
python -u -S -X utf8 tools/reload118_runs.py .local/new118/runs
python -S -X utf8 tools/reload118_report.py .local/new118 --output .local/new118/results
```

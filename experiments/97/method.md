# 97 · 已经标脏的区块

基于[第 95 轮](../95/method.md)直接分派，在 61,440 条产线的同一 16 个强加载区块中只改变标脏实现。P 为 95C 同一 jar，C 为三处已认证的标脏入口引入 [Fuse97](Fuse97.java)，三对 PC、CP、PC。保留之前所有行为计数，另核验每刻实际检查次数等于四类标脏之和。

核对 NeoForge 21.1.228 本地字节码。Level.blockEntityChanged 在 hasChunkAt 成立时取 LevelChunk 并 setUnsaved(true)。ChunkAccess 的写入仅置布尔值，LevelChunk 没有覆写。预绑定 16 个区块引用，位置解码后直接读当下 isUnsaved，必要时立即置位，不能假设同一刻其余时间都为真。假定同一线程、禁止卸载、没有监听该内部写入动作的第三方注入。失去布局资格或越界回到宿主。绑定计入认证。记录检查、真正翻转和所有生产事件。未主动保存，若全程热脏，不能外推到每个周期都清脏的世界。

[采集](../../tools/fuse97_runs.py) · [离线复算](../../tools/fuse97_report.py) · [测试](../../tools/test_fuse97_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-97` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/fuse97_report.py experiments/97 --output .local/check97
python -S -X utf8 -m unittest discover -s tools -p "test_fuse97*.py" -v
python -u -S -X utf8 tools/fuse97_runs.py .local/new97/runs
python -S -X utf8 tools/fuse97_report.py .local/new97 --output .local/new97/results
```

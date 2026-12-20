# 264 · 同一块平地带不带旧地形标志，另一侧会不同吗

[预案](Plan.md) · [逐次使用](uses.csv) · [区域](regions.csv) · [判断](generation.csv) · [写入审计](proof.csv) · [磁盘](terrain.csv) · [解开调色板后的变化](blocks.csv) · [环境](runs/manifest.json)

在独立服普通世界生成并正常关闭一次，复制相同快照。用 [255 的原始平地](../255/centres/1.bin) 改坐标到 (511,1)，占区域 (15,0) 的第 63 槽。plain 保持普通标签，mixed 和 shadow 在根增加 min_section=−4、max_section=20 的 blending_data。三服只对 (510..512,0..2) 加原版强加载，等九格可用，撤票、保存关服。无玩家，原随机刻和流体继续运行。shadow 安装 262 旁路，不跳过任何列。最后在不装探针的进程中重开 shadow，重复读写。该极端人工接缝用于放大差异，未验证历史版本的真实升级。

**实服确实消费了这个旧位。** 三次各 408 次查询，168 个不同的坐标与半径组合，plain 全否，其余全是。78 个组合落在 x≥512。查询遇到正例会提前结束区域枚举，不能按中心离哪个区域最近推导读了谁。mixed 和 shadow 都只读一条 4,096 字节的区块记录。逐列重建位图、顺序裁剪到每次查询并与原返回核对。shadow 仅另一区通过空判断，含旧记录的区域拒绝。该 worker 的 952 次受监测写入有 3 次不能证明为普通记录，符合混合世界应禁止接管的边界。

**不以关服快照证明生成相同。** 和 mixed 相比，plain 解包后 285,719 个方块状态不同，八个新生成区块的生物群系都有差异。旁路的生物群系完全相同，仍有 384 个方块状态不同，包含水、空气、熔岩、黑曜石、圆石和水位。冷重开后与 mixed 相差 1,320 个。这是各自跑到控制台确认可用后才撤票的世界，工作量与停止时刻不齐。差异不能自动归给旧位查询，也不能抹掉。下一步将比较点前移到 LevelChunk 刚从生成结果构造完成。保留混合世界的宿主扫描。

## 复现

本机须有已经接受 EULA 的 214 隔离服务端运行库。只复制其授权文件，世界在新工作区生成。

```powershell
python -S -X utf8 -u tools/seam264_runs.py .local/results-new264/runs .local/new264 .local/loop214a/seed --port 25264
python -S -X utf8 tools/seam264_report.py .local/results-new264 --output .local/results-new264
python -S -X utf8 tools/seam264_report.py experiments/264 --output .local/check264
```

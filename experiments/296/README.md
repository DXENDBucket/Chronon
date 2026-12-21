# 296 · 已进待发集合，原发送器仍取不到区块

[原定方案](Plan.md) · [首对归档](runs/manifest.json) · [逐站](path.csv) · [额度账本](pass.csv) · [两名玩家](peers.csv) · [队列](queue.csv) · [结局](end.csv)

**首对推翻了“完成玩家视图或就绪通知后，入队加额度足以发送”的假设。** 1BM 有 43 个同时满足这两个条件且上一次没有发出批次的机会。玩家视图更新完成的 11 次都取到了中心。另 32 次都从就绪通知返回，原版集合未空、额度未用尽，但选出零列，待发集合与余额未变。中心随后由常规机会发出。首个反例在第 129 刻命令后，第一站等 130.64 ms 到达这一边界，队长 1，余额 15.59，150.20 ms 时才真正发送。

Minecraft Java 1.21.1 实际字节码中，aqb.b(apz) 经后处理后返回的 Future 存在 apz.h。aqb.a(apz,dvi) 可在后处理内部直接调用 aqb.a(dvi) 并标记发送。发送器选列还要从 aqb.e(long) 经 apz.e() 复查同步依赖与 apz.d()，后者对 h 做 getNow。这里的空选取与 Future 尚未发布相符，第 297 轮直接查发布前后同一持有者和同一对象。

## 如何读这一对

保持第 295 轮档位、普通扫描、原碰撞和提前退出时间门。只在隔离服使用。0BM 对照，1BM 在合法触发点重新走原发送器，跳过第二次额度补充。两人每八刻各有一个原版回声包，计入双方开销。回声测服务端发起至收到响应，包含客户端处理。主循环只扣主动限速。

|每侧 768 个间隔|对照|接续|
|---|---:|---:|
|均值 / P50 ms|36.75 / 26.07|32.66 / 17.14|
|P95 / P99 ms|75.06 / 366.26|73.40 / 363.84|
|超 50 ms|199|158|
|及时应用 / 同时模拟|38 / 18|39 / 15|
|首圈 / 次圈实际放成|6 / 6|5 / 7|
|留守 / 移动回声 P95 ms|46.56 / 47.66|38.33 / 38.03|
|最久入队至选出 ms|355.80|191.45|

两侧各放成 12，背包各余 2。163 与 156 次远站地形应用都符合改建记录。留守玩家对照侧也发出了 11 列，核对总发送时已把两人相加。两服最后一次 Level 卸载均在第 772 刻。每服回声 192 个全回，双方发送队列和未确认批次已清空。单对且有重尾，不判定性能增益。

最初的复核误将每次进入发送器等同于成功取列，失败后按真实集合删除、发送和余额逐条追查。淘汰通知一到就直接尝试的路线，停止原十服计划，将三对、原门、慢消费者和恢复移到 297 的发布点实验。原始输入文件与摘要未改，清单同时保留原计划和实际样本。只在实际收到首对后运行 seal296。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/resume296_runs.py .local/results-new296/runs .local/new296 $mc $jar $version --reference .local/loop214a/seed --port 25296 --jobs 0BM 1BM
python -S -X utf8 tools/seal296.py .local/new296 .local/results-new296/runs
python -S -X utf8 tools/resume296_report.py .local/results-new296 --output .local/results-new296
python -S -X utf8 tools/resume296_report.py experiments/296 --output .local/check296
```

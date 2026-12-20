# 254 · 两厂生存继续使用实物，另有一波时差

[预案](Plan.md) · [运行器](../../tools/play254_runs.py) · [复算](../../tools/play254_report.py) · [双人实录](runs/play/) · [同快照回归](runs/relay/) · [进程触发情况](boots.csv)

**双方断线和正常关服后可继续建造。** 在 [253](../253/README.md) 通知方案的隔离服中，启动时挂载额外代理。原 Demo 12 安装包、11 个单独编译的原生模组和存档路径不改。客户端只在仓库临时实例安装。两个真实游戏客户端，五次登录会话，用脚本键鼠完成操作，控制台辅助传送、布置和检查。没有真人操控的测时数据。另有十次不接游戏客户端的独立服启动。

## 两个玩家带走了什么

- [首访](runs/play/data/visit.txt)双方争末件，4 号口先拿到。6 号口在断路、红石锁和离线期间不能擅自交货。东厂卸载后仍留两件已支付库存。[离线状态](runs/play/data/offline.png)与[实物](runs/play/data/delivered.png)分开核对。满桶期间没有扣货。西厂卸载后，6 号口在 2696、2704 刻依次从 0、4 号仓提货。
- 两人各建造一块，第三块保存在乙的背包。重连和[冷启动](runs/play/data/cold.txt)后仍是 6 号口、4 号仓、末笔 2704，两个余额均为 0。乙用末件[继续建造](runs/play/data/built.png)。复用 238 的玩家、区块、库存与原生账本验收。
- [到达记录](arrivals.csv)里乙去东厂在 493 发起、495 传送、497 核对实际位置并见发送、503 开始模拟。跨维度返回在 2606 发起、2609 位置确认、2610 见发送及模拟。这些是服务端时刻。未测到客户端可见帧。
- 首次和冷启动分别实际进入等待路径 996、445 次，计 59.08、43.52 ms。进入原检查前看到返回 968、381 次，包含整个进程。最长单次 4.281、2.174 ms。没有用这一计数推断每次都直接执行到续批。[观察处理](handlers.csv)首请求各 12.81、13.88 ms，第一服后续 49 次 P50 275.6 μs、P95 567.8 μs，冷启动后只有 2 次。

## 不能把终态一致写成逐刻相同

[端口 6 的各波状态](readiness.csv) · [绝对提货时刻和存档回执](visits.csv)。管理员脚本在新进程恢复同一检查点，明确加票、撤票、修线、切过滤器。disabled 关闭诊断，idle 挂载未反复读取，burst 反复读取。三组均挂载交接实验。

| 条件 | 首见断路 | 首次开放并收深板岩砖 | 收石砖 | 冷盘末笔刻 |
|---|---:|---:|---:|---:|
| 关闭 |248|264|280|280|
| 空闲 |240|256|272|272|
| 反复读取 |240|256|272|272|

224、232 刻均不可用。**首个可定位的分歧在 240 刻**，关闭组仍为 CHUNK，其余已到 CUT。三组均在看到断路后 16 刻从 4 号仓取深板岩砖，32 刻后从 0 号仓取石砖。原生库存、路由、能源、物品与事件顺序核对一致，含世界刻的回执在各自存档内正确，跨服并不相同。脚本根据确认信号推进，主机到达史未锁定。不能将差异归因于查询，也未证明观察完全无扰动。拒绝把它用作默认兼容优化的等价证据。下一次固定加票和修线的实收刻，再逐次比较原版与通知。

[第 360 刻](wave.csv)保留同一波的 1→2→1，核对[逐条派发](runs/relay/data/resume.txt)。它对应 222 和 228 的第 296 刻。resume 和 restart 两进程实际等待次数为零，不能证明恰在该波暂停时也成立。另验末件争用、旧配置拒绝、满桶、断路、取消和重启。未证明掉电原子性、任意第三方模组或所有红石电路等价。移除额外测试代理即回退。

## 复现

Windows、Java 21 和本地合法 1.21.1 资源，先后运行两个隔离套件。已有归档可直接执行首行。

```powershell
python -S -X utf8 tools/play254_report.py experiments/254 --output .local/review254
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/play254_runs.py play .local/results-new254/runs/play .local/new254-play $mc $jar $version --port 25754
python -S -X utf8 -u tools/play254_runs.py relay .local/results-new254/runs/relay .local/new254-relay $mc $jar $version --port 25754
python -S -X utf8 tools/play254_report.py .local/results-new254 --output .local/results-new254
```

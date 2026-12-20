# 255 · 驻留、收到与参与模拟是三个不同条件

[预先设计](Plan.md) · [时间线](visit.csv) · [生成请求与发布](stages.csv) · [完整间隔](timing.csv) · [原始记录和版本](runs/manifest.json)

服务端 1.21.1，Java 21.0.9，Windows 11。沿用 214 的种子工厂和 227 铜路，原版区块调度，未启用 253 通知。两台本地实际游戏客户端，服务器命令移动第二人，第一人留厂。正常 20 TPS，预热后 768 刻含 128 刻先导段，再留两人在线 768 刻，最后正常关服。248 次传送，前两圈每 16 刻一次，回到原点也算一站，只对七个远端作同距比较。三条件各一台，按 F、D、H 顺序，属于定位。未重放去限速服，未据此估算稳定提速。

|条件|首圈七次 get 合计 ms|其中该玩家挂起 ms|二圈 get ms|客户端提前超过 5 ms 写入|离开前中心参与模拟|两项均满足|
|---|---:|---:|---:|---:|---:|---:|
|F 无远端地形|2703.60|2655.06|75.42|5|4|4|
|D 已有远端地形|660.41|516.47|7.27|7|7|7|
|H 临时驻留|0.051|0|27.01|7|1|1|

D 从 F 正常关服后只补齐 14 个此前不存在的 region 文件。[七个中心](donor.csv)都保存为 FULL。有过居住时间，未移植 POI、实体和首站西侧原点区域。相同工厂、不同地形历史，无法把差值全部归给生成。F 与 D 七次传送前均无合法 FULL。H 从 F 的起点重置，第 9 刻给七列 33 级票，第 245 刻撤，首轮七次均验证级别和原持有者的 FULL。第二圈 H 有六次仍保留结果但级别已不允许直接使用，不能把重访等同于驻留。

F 的第 177 刻发出第四次传送。相对命令，20.26 ms 发布结构引用，98.59 ms 玩家更新进入同步 FULL，1469.41 ms 才首次请求中心生物群系步骤，1469.42 ms 发布，1474.55 ms 发布 FULL，1474.57 ms 流体读取返回。1375.98 ms 的 get 中有 1367.93 ms 挂起。[实际栈](waits.csv)经过 dcw.b_、aqs.a 和 bph。慢段在请求步骤 3 之前。start 是持有者被请求，可重复，publish 在完成结果的方法入口，均未加 Future 回调。不能把 1449 ms 归入生物群系算法。

|条件|全程均值 / P50 / P95 / P99 / 最大 ms|超 50 ms|主线程 CPU ms/刻|分配 MB/刻|卸载 ms/刻|在线收尾分配 GB|
|---|---|---:|---:|---:|---:|---:|
|F|39.14 / 45.95 / 64.21 / 88.95 / 1441.04|242|32.90|47.94|22.81|11.31|
|D|35.69 / 45.52 / 60.18 / 81.68 / 369.41|231|32.31|46.94|23.30|11.06|
|H|41.90 / 49.56 / 57.36 / 64.44 / 79.92|308|39.41|62.19|34.38|9.21|

口径沿用 214 的 span 扣主动限速。恢复段另列 [after](after.csv)，保留墙钟限速。三服末次单刻分配至少 10 MB 分别在尾段第 127、125、110 刻，此标记不能证明队列清空。[三服均交付 40,960 件](stock.csv)。H 的首圈虽几乎没有同步读取成本，但全程每刻平均多出约 11.56 ms 卸载处理，模拟和发送总量也不同。不采用常驻作为透明优化。

## 核对边界

- 坐标按实测玩家入口对齐。flags 位 1、2、4 分别表示持有者、已有 FULL、按级别可用。取值只读现有结果。模拟是中心列实际进入 ServerLevel.tickChunk，不能推论每台机器都工作。send 是发送入口，apply 是第二人客户端区块替换返回。按同列发送、接收等长且时序合理才按秩配对。无结果用 −1，早于命令的 publication 可为负值。没有测首帧或亲手点击。
- 两进程用系统墙钟，服务端单调钟对墙钟的偏移范围 1.88～2.11 ms。before_next 直接比较墙钟，clear 另留 5 ms 敏感区，非误差上界。F 两次余量为 0 和 0.524 ms，均不判早晚。26 次 JVM uptime 夹测给出共同偏移区间，以中点投影 G1 Pause 日志。42 次 get 与已记录 GC 交集为零，未排除其他安全点和 OS 抢占。park 是当刻该玩家挂起总和，和 get 不可相加。
- 首次客户端探针在返回处读已失效的局部变量，[字节码校验失败](verify-failure.txt)。改在入口取坐标，整组从头重采。关闭探针和票只需不挂本轮 agent。未改 Demo 12。

## 复现

沿用 [214](../214/README.md) 本机快照、已许可游戏资源、JDK 21 和计数器工具。数据复核只需最后一行。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/visit255_runs.py .local/results-new255/runs .local/new255 $mc $jar $version --reference .local/loop214a/seed --port 25255
python -S -X utf8 tools/terrain255.py .local/results-new255 .local/new255/terrain
python -S -X utf8 tools/visit255_report.py .local/results-new255 --output .local/results-new255
python -S -X utf8 tools/visit255_report.py experiments/255 --output .local/check255
```

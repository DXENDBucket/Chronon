# 275 · 客户端先下落，服务端再改确认号

[计划](Plan.md) · [客户端观测](Watch.java.in) · [服务端接收](Inbound.java) · [位置变化](moves.csv) · [纠正来源](correction.csv) · [逐站](station.csv) · [采集清单](runs/manifest.json)

## 定位第一处分歧

Minecraft Java 1.21.1 本机原客户端的 LocalPlayer.tick 先问 LevelReader.hasChunkAt，ClientLevel.hasChunk 在本版本直接回答 true。这个判断没有取得实际的碰撞区块。BlockCollisions.computeNext 要从 Level.getChunkForCollisions 取 FULL，允许返回空，缺失时会跳过这一格。客户端收到新绝对位置后，第一次移动的竖直分量为零。地面还没到时，原版物理仍然计算重力，下一次移动的竖直分量正好是 −0.08 × float(0.98)。服务端原移动处理检查新碰撞，拒绝后调用位置回传，下一次操作需要匹配新编号。

对照本机映射和字节码。客户端 geb.l 的 dcw.f，fzf.b(II)，dca.computeNext 对 dca.a 和 dcc.a_ 的实际返回，geb.a 的进出位置与父类更新完成后的速度，vt.a 的发送入口；服务端 aru.a(ahg) 在原线程检查后记录同一列运动。按位置编号和顺序对齐双方 133 个带坐标移动包，不按不同进程的时钟猜因果。原版碰撞求解和用物判断不变。

|原池|位置编号|客户端更新|带坐标包|脚下缺失且首次下落|真实地面挡住相同位移|服务端碰撞纠正|建成|
|---|---:|---:|---:|---:|---:|---:|---:|
|普通扫描 B|27|112|74|15|61|15|5/7|
|受控空区 E|23|112|59|13|73|13|2/7|

每次从 −60 下落至 −60.07840000152588 的移动都在客户端取得中心列之前，原迭代器查脚下返回空。另有 13 次缺失发生在已经下落之后。28 次首次下落都能在服务端找到原包、新碰撞拒绝及后继位置号，7 次用物在新号确认前发出并被挡住。其余 7 次同样在本站发生过碰撞修正，但最终接受了操作。E 的第 179 刻有工作线程的生成事件插在修正和发号之间，核对只要求同一玩家主线程操作连续。14 个落点保存的脚下块均为草方块。该结果只适用于这组受控平坦地形。

[Lithium 0.15.4 的 1.21.1 问题记录](https://github.com/CaffeineMC/lithium/issues/771)提到非标准世界的 getChunk 行为会破坏碰撞假设。本实验真实客户端在初次接收前也出现“更新门通过、碰撞无数据”。[Paper 世界配置](https://docs.papermc.io/paper/reference/world-configuration/)另有阻止移动进入未加载区块的选项。这里只借鉴其区分加载状态的思路，不阻止玩家移动，不复用代码。

## 完整服与局限

沿用 [272](../272/README.md) 的双客户端 248 次传送、两类扫描、原池与所有检查，保留每服 40,960 件实物。每服预热 520 刻，记录 768 个完整间隔，另留 768 刻在线恢复。一次启动因在 JVM 已丢弃的局部槽读 this 而失败，见 [错误](rejected.txt)。客户端退出，该份未收为样本。改到父类物理更新完成后取值，加入无窗口方法校验。

|服|完整均值 / P50 / P95 / P99 / 最大 ms|超 50 ms 刻数|CPU ms/刻|分配 MB/刻|停发后 GB|七站 get 总 ms|建成 / 先前已确认又被挡 / 早于模拟建成|末档卸载|
|---|---|---:|---:|---:|---:|---:|---|---:|
|0BM|38.34 / 47.52 / 59.50 / 111.85 / 308.56|258|35.14|50.49|19.41|1085.24|5 / 2 / 3|0|
|0EM|35.91 / 46.91 / 57.54 / 67.86 / 140.89|227|33.12|51.64|29.94|136.23|2 / 5 / 1|0|

只有一份每种扫描，含显式诊断，不据此估计净加速。E 进服期间用户报告隐藏窗口限制真实鼠标，检测到 Windows 裁剪矩形从整个桌面缩到与测试窗口相符的范围，已恢复。该次干预为潜在扰动。后续测试要求在客户端进程内阻止请求。下一步只给脚下已验证、无其他写者的地面提供碰撞数据，未知时原路返回。

## 复核

按 [270](../270/README.md) 准备资源。先运行 `python -S -X utf8 tools/contact275_verify.py`。归档为修复鼠标隔离前的采集，重跑使用当前受保护的测试入口。

```powershell
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/contact275_runs.py .local/results-new275/runs .local/new275 $mc $jar $version --reference .local/loop214a/seed --port 25275
python -S -X utf8 tools/contact275_report.py .local/results-new275 --output .local/results-new275
python -S -X utf8 tools/contact275_report.py experiments/275 --output .local/check275
```

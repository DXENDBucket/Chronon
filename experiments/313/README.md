# 313 · 只有赶在本刻普通发送前的一类慢

复用 [310](../310/README.md) 和 [311](../311/README.md) 的完整独立服记录。上一阶段 148 项输出复算一致。用 [phase313_report](../../tools/phase313_report.py) 按服、连接、发送次序连接 1,579 份远站中心。先查标记是否在唯一的实际发送调用内，再对齐同刻普通调用与下一次机会。769 在正式结束与恢复交界重复，按单调时间找相邻调用。311 复用 310 的逐批核验，原表的 series 仍是 310，以目录隔开。

[逐份](alignment.csv) · [汇总](timing.csv)。以旅行者普通调用**入口**为参照。inside 用所在调用，before 用同刻稍后的调用，after 用下一刻的调用。gap 为参照减发送标记，wire 为标记到客户端网络处理器入口，relative 为 wire 减 gap，跨进程按 ±5 ms 粗看。feedback 到服务端处理批回执，含游戏线程等候。下表只列有客户端细探针的样本，时间为中位 ms，各列独立取分位。

|组|位置|份数|wire > 40 ms|gap|wire|relative|feedback|
|---|---|---:|---:|---:|---:|---:|---:|
|310|普通调用内|410|0|−0.08|0.59|0.64|2.04|
|310|普通调用前|165|116|42.90|43.21|0.39|49.28|
|310|普通调用后|111|0|39.83|1.00|−39.66|2.56|
|311|普通调用内|288|0|−0.09|0.51|0.60|2.92|
|311|普通调用前|127|84|41.77|42.58|0.48|49.62|
|311|普通调用后|53|0|43.30|1.00|−43.30|36.84|

**先按刻内位置拆分。** 前置 292 份网络入口全部在同刻普通机会 ±5 ms 内，含 311 加回声的样本。后置也经常距下一机会超过 40 ms，却全都没有超过 40 ms 才到网络入口。310 关闭细探针，前置 135 份批回执中位 50.73 ms，全部晚于普通机会。后置 64 份有 16 份能早于下一机会就处理回执。单看反馈不能定位出网。

本地 1.21.1 字节码显示 MinecraftServer 先对玩家调用 aru.f，末段 arq.a 普通发送后调用 aru.g。对应[暂停和恢复刷新](https://mappings.dev/1.21.1/net/minecraft/server/network/ServerCommonPacketListenerImpl.html)。arr.a 在暂停且由主线程发送时给 [Connection](https://mappings.dev/1.21.1/net/minecraft/network/Connection.html) 传 false，vt.c 据此选择 [Netty 的 write 或 writeAndFlush](https://netty.io/4.1/api/io/netty/channel/ChannelOutboundInvoker.html)。本机 lib/15.jar 对应 netty-transport 4.1.97.Final。其他时点也可刷新。标记在 arq 组包前，尚未证实每个包实际用了哪个分支。只选前置单中心完整批，下一轮在两侧都接续，改变批结束的刷新位，避免把接续机会本身当成刷新收益。没有改玩家配置、引入额外包或复用外部源码。

```powershell
python -S -X utf8 tools/beyond_feedback.py
python -S -X utf8 tools/phase313_report.py experiments/313 --output .local/check313
```

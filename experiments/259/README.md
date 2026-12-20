# 259 · 固定同一观察条件，端口 6 也能晚一波

[预案](Plan.md) · [三次顺序](comparison.csv) · [逐波与收据](timeline.csv) · [观察答复](observed.csv) · [原始资料](runs/manifest.json)

沿用 [257](../257/README.md) 的 Demo 12 隔离独立服、原停服点、通知和命令。加票固定第 236 刻末，修线固定第 259 刻末。原来的三个设置按顺序循环移位两次。跨轮重新核对输入世界、服务端和模组，按观察设置逐字节比对动作。每次都是全新 JVM，不是同一服的连续三波。

|同一条件|第 240 刻三次结果|第一次看见断路|末笔回执|
|---|---|---|---|
|关闭诊断|断路、断路、区块未就绪|240、240、248|均 280|
|诊断空闲|区块未就绪、断路、断路|248、240、240|均 280|
|两路反复观察|断路、断路、断路|240、240、240|均 280|

同一档内也有八刻差异。加票时刻相同不足以锁定异步完成，诊断开关也不能单独决定它。三份不足以排除观察改变到达概率。254 根据看到断路的时刻再修线，本轮将修线时刻固定在最晚到达之后。九份均在 264 交深板岩砖、280 交石砖。不能据此把 254 当时的付款差异抹去。

另一次 33 级预备仍在正式加票前的 226～230 刻连续五次返回 WAIT，普通双路同位置均为 OFFLINE。两轮共十次答复来自两次启动。235 刻原版条件仍为假。两次短票服均未进入通知等待，不能估算通知在该条件的效果。[冷启](cold.csv)再次核对库存与收据，未多交一件。风险边界及回退同 257，不进入发行版。

## 复现

使用与 257 匹配的输入。重建时先以同一停服点生成一份 257，再用同一新停服点运行本轮并附加 `--new-hold`，复算时附加 `--reference .local/results-new257`。复核仓库记录直接用最后一行。

```powershell
python -S -X utf8 -u tools/repeat259_runs.py .local/results-new259/runs .local/new259 .local/game254a-relay/relay/relay --port 25259
python -S -X utf8 tools/repeat259_report.py .local/results-new259 --output .local/results-new259
python -S -X utf8 tools/repeat259_report.py experiments/259 --output .local/check259
```

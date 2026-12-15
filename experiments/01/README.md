# Chronon · Project 100 μs

在固定输入和模拟规模下测量 Minecraft 服务端 Tick 的成本，同时寻找 50 ms 预算可以持续承载的规模。

[技术栈与模块规划](docs/tech-stack.md) 说明当前选择、下一阶段构建方案，以及引入其他语言、SIMD、并行与新宿主的条件。

## 实验 01　维护索引什么时候比重新查询更省？

[研究记录](docs/round-01.md)　·　[交互图表](results/index.html)　·　[复现步骤](docs/protocol.md)　·　[原始数据](results/)

在 1.21.1 NeoForge 独立服中，384 个盔甲架、每刻 1,024 次固定区域查询，均匀低移动时整刻均值从 **868 降到 496 μs**。拥挤高移动时从 **3,208 升到 3,351 μs**。这是一套限定工作负载的研究夹具，只有脚本发出的固定查询会使用候选，普通游戏查询保持原逻辑。

用浏览器打开本地 `results/index.html`，可切换指标与独立配对组。只需 Python 3.13 标准库即可校验数据并重新生成摘要。

```powershell
python tests/evidence.py
python scripts/analyze.py results/latency results/capacity results/spike
python scripts/spike.py results
python scripts/chart.py results
```

## 代码入口

- [独立算法](src/chronon/core/Sensors.java) 使用水平格子的写入版本，按传感器缓存有序列表。
- [场景驱动](src/chronon/Fixture.java) 生成固定轨迹、执行原查询和候选、逐刻消费结果。
- [服务端测量](src/chronon/Lab.java) 与 [Mixin](src/chronon/mixin/) 记录 Tick 时间及宿主查询和移动。
- [独立校验](tests/SensorTest.java) 与 [宿主校验](tests/chronon/Checks.java) 覆盖顺序和失效。
- [运行计划](plans/) 与 [运行器](scripts/experiment.py) 控制快照重置、预热、配对顺序和结果保存。

下一轮从拥挤场景约 2.5%–5% 移动的转折区继续，单独改变失效格子的边长。普通内容模组、集成服和自然玩家存档均未验证。

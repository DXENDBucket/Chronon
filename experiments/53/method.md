# 53 · 同一独立服进程内交替安排主线程

[结果](README.md) · [主线程探针](Cpu53.java) · [本地桥](cpu.rs) · [采集](../../tools/cores53_runs.py) · [复算](../../tools/cores53_report.py) · [测试](../../tools/test_cores53_report.py)

## 要隔离的影响

[第 51 轮](../51/README.md)给出相近分配量下速度不同的进程。多个新 JVM 的对照无法把编译、处理器选择和外部负载拆开。这一轮在同一个进程内干预独立服主线程可用的处理器集合，用相同持料量和产出批次比较。若干预的影响与先前 A、B 版本差处于同一量级，后续比较至少应加入同一核心集合下的对照。未在旧实验里测过每刻的核心落点，无法据此补填。

## 操作系统和适用范围

Windows x64，读取 [GetSystemCpuSetInformation](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getsystemcpusetinformation) 返回的[逻辑处理器拓扑](https://learn.microsoft.com/en-us/windows/desktop/api/winnt/ns-winnt-system_cpu_set_information)。按记录长度前进。仅支持小于 63 个逻辑处理器的单处理器组，选包含最多逻辑处理器的末级缓存域，排除独占分配的核心。该域内需要两类 `EfficiencyClass`，数值高的一组称 H，低的一组称 L，原始掩码称 U。原始调度仍可能在选定域外运行。H、L 表示 Windows 的分类，未确认具体微架构和频率。没有调整电源模式、其他线程、编译器或 GC 的调度，未隔离后台负载。

[SetThreadAffinityMask](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setthreadaffinitymask) 只作用于隔离进程当前服务端线程，在被测刻之前调用。保存上一个掩码，对照本进程预期，结束时还原。空掩码、设置失败、意外变更、跨线程或首尾样本落在集合外都会中止。转移前的设置成本不在计时区间内，转移后的缓存影响和所有工作刻内等待留在结果中。U 段可能继承刚才的调度落点。切换只为诊断，未把它实现成优化策略。

JNI 桥接 [GetCurrentProcessorNumber](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getcurrentprocessornumber) 和 [QueryThreadCycleTime](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-querythreadcycletime)。在原始时钟与 CPU 计数范围外读当前逻辑处理器和线程计数。周期覆盖稍宽，包含原有读时钟及计数器成本。周期读数单列，不除以标称频率换算耗时，也不当作指令数。首尾不同证明至少一次变化，首尾相同无法排除中途迁移。原代码哈希不变，仅额外生成临时探针。禁止将这些测量加入玩家实例。

## 配对

沿用[第 50 轮宿主、快照和交付检查](../50/method.md)。独立服使用 Minecraft 1.21.1、NeoForge 21.1.228、HotSpot 21.0.9，4,096 条完整压机线，前 224 刻空载。之后每遍均有 64 台直接装料，64 刻预热、96 刻正式。A 为原压机，B 是实验用空槽快退，均未改写漏斗。每个正式窗口 16 刻，2 次同步出料，128 件。每遍每种模式 32 刻，各 256 件。

| 组 | 进程顺序 | 第一遍 348 至 443 刻 | 第二遍 508 至 603 刻 |
|---|---|---|---|
| 0 | A B | U H L L H U | U L H H L U |
| 1 | B A | H L U U L H | H U L L U H |
| 2 | A B | L U H H U L | L H U U H L |

预热均为 U。每种模式在每遍的每个位置出现一次，镜像配对抵消各进程内部的线性时间趋势。每种版本仅三个独立进程。A、B 在组内处于不同的 JVM，不能借用 H、L 的进程内对照强度直接给两个版本排名。均值差按同进程取 L 减 H，正值表示 H 更快。各模式单独合并每种版本的 192 刻，保留脉冲、GC、保存和离群值。按最近秩计算分位数，单个短窗的 P99 等于最大值。按完整一遍的 96 刻检查队列、完成量及 50 ms 超时余额，未用不相邻的同模式样本拼出积压序列。

## 复现

[清单](runs/manifest.json)包含采集基线、硬件、Windows 拓扑、原始及候选掩码、JVM、Rust、源与产物哈希。没有提交编译出的 DLL。离线复算使用 Python 3.11 以上标准库，在标签 `experiment-53` 的仓库根目录执行。

```powershell
python -S -X utf8 tools/cores53_report.py experiments/53 --output .local/check53
python -S -X utf8 -m unittest discover -s tools -p "test_cores53*.py" -v
python -S -X utf8 tools/continuity.py --check
```

实测另需已有 EULA 的[独立服环境](../48/method.md)，以及带本机链接器的 Rust 工具链。不需要外部 Rust 包。主线程设置只在新建的测试进程内有效。

```powershell
python -u -S -X utf8 tools/cores53_runs.py .local/new53/runs
python -S -X utf8 tools/cores53_report.py .local/new53 --output .local/new53/results
```

# 58 · 在正常调度的独立服比较两种判空方式

[报告](README.md) · [采集](../../tools/deploy58_runs.py) · [复算](../../tools/deploy58_report.py) · [测试](../../tools/test_deploy58_report.py)

## 预先约定

P 只有整刻测量和方块实体区间等原有观察。S 直接调用原版木桶 isEmpty，删除[第 55 轮](../55/method.md)开关。I 使用[第 56 轮](../56/method.md)的跟踪列表和[第 57 轮](../57/method.md)的置位重读。每次新进程，正常 20 TPS，默认系统调度。三组顺序 PSI、SIP、IPS。每一臂在每个位置恰好出现一次。基线和候选加载同一套测试脚本。不同处理只启用对应的 Mixin 配置，无逐槽探针。

主要看 64 台和用过的空桶两段，各组取 P 减候选的完整 Tick 均值差。只有两段各自三组同向改善、合并 P99 没有变差才将该候选作为扩大规模的首选。同时核查两次投料的分位、超 50 ms 和生产量。三组主要用于筛选，任何单段优势都不代表可发布或已经提高了容量。未过线时先测 P 的规模边界，避免把筛选结果当作既成优化。

## 负载和边界

沿用[第 49 轮独立服](../49/method.md)快照、参数与 Stone Line A，4,096 台压机、4,096 个原版漏斗、8,192 只原版木桶。原版这里仅指方块种类，服务器运行 NeoForge 21.1.228 和实验模组。每次 JVM 都先安装完整场景。9 次串行启动，无持久亲和设置。[清单](runs/manifest.json)包含硬件、JVM、参数、构建、脚本、顺序和原始文件哈希。使用[第 57 轮](../57/README.md)的已验证源码，主测不载入额外计数器。

每段 96 个正式 Tick。先全部空闲，预热 128 刻。接着给 64 台压机预置各 20 件，预热 64 刻。再给每只上桶同时投料，每 16 刻投一次，共 8 次。分别使用第 0 格和第 26 格，中间组反转两段顺序。预热各 32 刻，正式结束后各增加一刻只排空。最后保持全空，预热 32 刻，审计确认每只上桶仍仅有第 0 和第 26 格保留非单例引用。脚本在每段末检查实物，不用理论产量代替实际结果。

计时覆盖 tickServer 方法和脉冲投料，含同步等待，排除初始布场、直接预装、阶段审计、主动等待与关服。库存写入、重建之外的索引日常维护、回退与所有主线程分配在内。创建列表和装载成本未计入稳态。分位按最近秩，合并三进程数据，单进程与组内方向单列。队列是主线程任务队列。区段和全程分别从零计算每刻 50 ms 预算未消化的余额，最低为零。全程跨度还含审计和限速。不能据此推断异步存盘和后台线程全部排空。

## 复现

从标签 `experiment-58` 根目录离线复算。

```powershell
python -S -X utf8 tools/deploy58_report.py experiments/58 --output .local/check58
python -S -X utf8 -m unittest discover -s tools -p "test_deploy58*.py" -v
python -S -X utf8 tools/continuity.py --check
```

重跑另需[隔离服环境](../48/method.md)。每次选用新目录。

```powershell
python -u -S -X utf8 tools/deploy58_runs.py .local/new58/runs
python -S -X utf8 tools/deploy58_report.py .local/new58 --output .local/new58/results
```

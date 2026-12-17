# 121 · 同一环境从原始版本到组合候选

回到[第 92 轮](../92/method.md)的固定世界、正常模拟距离和模拟频率、真实漏斗、输出槽、供电与同步交付。三对 PC、CP、PC 独立服，用历史清单分别锁定 92P 和 [106C](../106/method.md) 的实际 jar。未启用同步资源采样、额外 GC 日志、编码探针或扰动测试。使用两套各自的真实路径核验、相同的原始时钟、完整事件顺序摘要和末槽审计，重新采集所有进程。启动和一次性填料在首刻时钟之前，布局资格建立和撤销另报，列表首检在暖机内。

每台上桶 64 件，第 121 至 480 刻为 45 个完整周期，240 秒仅为单次超时保护。继续推进至 520 刻，必须全部交付。同步交付负载不使用错相输入。先比较每对，再看合并分布。长期供料、自然保存与动态编辑由单独试验限定边界。不能把历史各轮节省量直接相加。

[采集](../../tools/proof121_runs.py) · [离线复算](../../tools/proof121_report.py) · [测试](../../tools/test_proof121_report.py) · [环境和哈希](runs/manifest.json)

在标签 `experiment-121` 根目录执行。前两条命令离线验证，后两条使用新目录实测。

```powershell
python -S -X utf8 tools/proof121_report.py experiments/121 --output .local/check121
python -S -X utf8 -m unittest discover -s tools -p "test_proof121*.py" -v
python -u -S -X utf8 tools/proof121_runs.py .local/new121/runs
python -S -X utf8 tools/proof121_report.py .local/new121 --output .local/new121/results
```

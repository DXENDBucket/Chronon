# Chronon 研究助手

[三个任务](../tools/assistant_tasks.py)独立构造输入，用[同一个命令](../tools/assist.py)生成、调用和验算。它们没有仓库写权限、任意命令入口或网络检索工具。模型只能交回答案。本地程序写入已被 Git 忽略的 `.local/assist/`，不把模型建议当成实验结论。

## 从仓库根目录开始

Python 3.11 以上，标准库即可。建议在性能采集结束后运行，避免把预览、验算和网络等待混入计时。

```powershell
# 只生成三个完整请求，检查发送内容
python -S -X utf8 tools/assist.py

# 离线跑通手写样例和本地核验
python -S -X utf8 tools/assist.py --demo

# Windows 可选的一次性设置，掩码窗口中确认加密保存
python -S -X utf8 tools/assist.py key-save
python -S -X utf8 tools/assist.py key-status

# 真实调用，默认 Sol 读表和选题，Astra 构造反例
python -S -X utf8 tools/assist.py all --send

# 只查当前项目可见的模型 ID，不发起推理
python -S -X utf8 tools/assist.py models --send

# 两个模型分别读同一份数据，不提供对方答卷
python -S -X utf8 tools/assist.py review --profile pair --send --catalog
```

只有 `--send` 允许联网。默认按当前环境的 `OPENAI_API_KEY`、本机加密副本、交互终端隐藏输入的顺序取值。显式加 `--dialog` 会跳过前两项，使用一次性 Tk 窗口，取消或 4 分钟超时就停止。不要在命令行参数、仓库或聊天中粘贴密钥。已公开的密钥应[撤销并更换](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety)。

Windows 上 `key-save` 在点“加密保存”后使用[当前用户的 DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata) 写入 `%LOCALAPPDATA%\Chronon\openai.dpapi`，再次运行会更换密钥。当前用户运行的其他程序也能解密。仅在可信用户和代码环境中启用，各工作副本共享该密钥。`key-status` 只检查文件是否存在及环境变量优先级，不解密。用 `python -S -X utf8 tools/assist.py key-delete` 删除本机副本，平台密钥及环境变量仍需单独处理。这三个命令都不联网。

模型清单取自 [GET /v1/models](https://developers.openai.com/api/reference/resources/models/methods/list)，只在本机存储时间、模型 ID 与可用的停用日期。清单中可见不保证每种接口都能调用，也无法确认额度抵扣。模型查询不发送研究材料。

## 单独使用

```powershell
python -S -X utf8 tools/assist.py review --scenario sync-1 --send --dialog
python -S -X utf8 tools/assist.py challenge --send --dialog
python -S -X utf8 tools/assist.py scout --topic "协同编辑器怎样增量维护撤销后的全文索引？" --send --dialog

# 也能用外部生成的 JSON，文件只在本机读取
python -S -X utf8 tools/assist.py challenge --check examples/assist/challenge.json
```

### review　独立审查

从[第 44 轮的窗口表](../experiments/44/windows.csv)与[事件表](../experiments/44/events.csv)提取一个负载，固定来源哈希。默认 sync-1，也可选 sync-0、sync-20、async-0、async-1、async-20。数字代表每刻改动区块数，sync 要求强制刷新。发出 24 行配对窗口、两个最慢刻的摘要与计时定义。只测整刻的 bare 两窗都是原路径，其他组 A 是原路径，B 是按时间戳写头。模型只见 A、B 和对照设计，看不到结论、实现名称、路径或原始日志。这是隐藏作者结论的独立读表，数据本身仍可能暴露哪条路径更快。

模型提交逐组胜数、带行号的发现、替代解释和证伪办法。本地根据正式刻均值重算每组 B 比 A 快的进程数，另列整窗胜数。行号有效不代表文字解读正确。胜数不符时保留差异并返回非零退出码。

### review --scenario attachments　第 46 轮复核

```powershell
python -S -X utf8 tools/assist.py review --scenario attachments
python -S -X utf8 tools/assist.py review --scenario attachments --send
```

先预览，再发送。此选项读取固定哈希的[108 个窗口](../experiments/46/windows.csv)、[18 行附件分组](../experiments/46/costs.csv)和[10 行文件案例](../experiments/46/runs/guard/cases.csv)。只发送选定字段和设计说明。模型知道 A 为对照、B 为采集，未见报告与原始日志。按 f0、f3、f4 分别核对同负载、同实体路径下 B 的 12 刻均值严格更低的窗口数。整窗另含准备和跟踪。两组都执行真实写入，差值表示观测与进程间波动。

第 46 轮完成采集后，Sol 独立读表的胜数为 10、7、8，各 18 对，与本地复算一致。它标出的 f0-30 极端窗口经逐刻 JFR 复核后列入[报告](../experiments/46/README.md)。另用 scout 讨论下一轮 CPU 时钟分辨率，长窗口核对和短窗调度追踪留作待测方案。两次估算共 0.042838 美元。

### review --scenario paced　第 47 轮整刻审查

```powershell
python -S -X utf8 tools/assist.py review --scenario paced
python -S -X utf8 tools/assist.py review --scenario paced --send
```

只从[逐进程表](../experiments/47/runs.csv)抽取 54 行的数字字段，附计时与顺序定义。A、B、C 分别对应报告的 H、B、I。三个场景独立复算轻量组 B 比 A 均值更低的进程数和 P99 胜数。detail 前缀的额外计时行只用于审查。第 47 轮采集后 Sol 的均值胜数答为 3、3、3，与本地一致，本次估算 0.024688 美元。它提出的运行位置问题另用[同位置对照](../experiments/47/positions.csv)复核，保留进程次序的局限。

### challenge　反例生成

只发送[冻结成本表](../experiments/11/model.json)中的服务和切换费用、阈值规则及输出格式。每条候选由若干 `(s, d, repeat)` 块组成，按稀疏、密集的次序重复。必须恰好有 256 个稀疏刻、256 个密集刻。本地展开前先检查边界，拒绝重复轨迹。模型无法指定程序、路径或执行参数。

[实验 12 求解器](../tools/adversary.py)重算在线成本、含切换费用的离线最优与精确最坏比。只有本地核对会读取[旧输入集](../experiments/12/results/inputs.json)。完全重合的轨迹标出原名，未重合也不保证新颖。结构合法但长度不对的轨迹单独拒绝计分，其他候选继续校验，最后返回非零退出码。达到已知上界只能证明复现了[旧模型的最坏情形](../experiments/12/proof.md)。真实 JVM 和新算法仍需独立实验。

### scout　质疑路线与跨领域选题

只发送显式选题或默认问题，独立于前两个助手和本地实验材料。输出两个方向，分别列出假设、基线、不可牺牲的行为、实验、指标、推翻条件与检索词。工具只验证格式，未检索论文或证明新颖性。选题会原样保存，联网时也会发给服务端，请勿输入秘密或私人信息。常见密钥和本地路径检查只能减少误操作。

可以把最有可能出错的前提、必须保持的行为与已有观测写入选题，让助手提出能取代原路线的简单实现，以及能令当前验收失效的反例。常规选题与复核优先 Sol。需要高强度推理时再用 Astra。按任务价值与剩余额度安排数量。多份答案相同仍须独立实测。

[第 48 轮](../experiments/48/README.md)由 Sol 先提独立库存核对与不引入调度器的方案，再由 Sol 和 Astra 各自质疑现有验收和下一轮对照。Sol 提醒检查槽位。在本地反转压机选槽方向，证实旧验收漏报。Astra 建议信号读取的单刻反例与空回调诊断，尚待实测。四次按本地用量估算共 0.112005 美元。

## 首次联调记录

第一次反例请求在 4,096 个输出 token 时未完整生成。调整生成设置后，三个助手都交回结构化答卷。这是一次接口联调，样本不足以比较模型能力。

- 盲审的 bare、light、jfr 胜数答为 2、3、4，本地复算为 1、3、5。原始答卷与本地核验分别保留，未把错误数字写回实验报告。
- 反例中一条只有 128 S、256 D。另两条依次复现 periodic 和 block，成本比分别为 1.12045344 和 1.00858610，均低于已知界。随后加入逐条校验和归档比对，使用首次答卷离线回验。
- 跨领域选题提出交通与仓储仿真的密度突变、制造产线的热点迁移。尚未核查文献或实测。

之后调整了盲审配对和反例数量提示。2026-12-17 用新提示对 sync-1 运行一次 `review --profile pair --send --catalog`，清单中含两个 ID，Sol 和 Astra 分别独立交回答卷，三组胜数都与本地复算的 1/3、3/3、5/6 一致。按下表合计估算 0.072455 美元。提示、模型和推理配置都变过，无法单独归因。手写[盲审](../examples/assist/review.json)、[反例](../examples/assist/challenge.json)和[选题](../examples/assist/scout.json)用于离线检查，与真实答卷分开。

## 结果、预算与局限

每次运行生成独立目录。名字以 preview、example、import 或 api 开头，分别代表预览、手写演示、离线导入或真实调用。每个角色独立记录。

| 文件 | 用途 |
|---|---|
| request.json | 请求体，含指令、输入与输出约束，不含认证头 |
| usage.json | 有可核算用量时记录模型、token、估算费用和是否完成 |
| answer.json | 完整解析的模型输出或离线答卷，视为未经验证的数据 |
| checks.json | 本地复核结果 |
| report.txt | 分开呈现建议与核验的纯文本摘要 |

使用[Responses API](https://developers.openai.com/api/docs/quickstart) 和[结构化输出](https://developers.openai.com/api/docs/guides/structured-outputs)。标准处理，`store=false`，不发送历史消息。加 `--catalog` 会先查一次清单，仅打印所选模型的可见性。推理请求遇到 403 或 404，跳过同批中该模型的其余任务，继续其他已选模型，最终以失败退出。其余 HTTP 错误、超时、拒答和截断会停止后续调用。不自动重试或降级。已解析但不符合任务约束的答卷单独标记失败，不影响其他角色的本地验算。

每次最多 24,000 字节请求体。使用 `auto` 时 review 和 scout 选 Sol，challenge 选 Astra。也可手选下表配置。估算忽略缓存折扣，Sol、Astra 的标准输入价分别为每百万 token 2 和 8 美元，本地保守地按全部输入计[默认 30 分钟缓存写入价](https://developers.openai.com/api/docs/guides/prompt-caching)。两者只核算 32,000 以内的输入 token，保留单次预留余量。调整时复核[价目表](https://developers.openai.com/api/docs/pricing)。

| --profile | 快照与推理强度 | 输出 token 上限 | 每百万输入和输出 token 的美元估价 |
|---|---|---:|---:|
| sol | [GPT-6.2 Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol)，medium | 16,384 | 2.50 / 10.00 |
| astra | [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra)，medium | 16,384 | 10.00 / 40.00 |
| pair | Sol 和 Astra 独立接收相同材料 | 分别限制 | 分别计费 |
| mini | [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini) 2026-03-17，none | 8,192 | 0.75 / 4.50 |
| full | [GPT-5.4](https://developers.openai.com/api/docs/models/gpt-5.4) 2026-03-05，medium | 16,384 | 2.50 / 15.00 |

`.local/assist/budget.sqlite` 按 UTC 自然月累计本地估算。默认月预算 180 美元，单次命令可用 `--monthly-usd 20` 等参数选择 1–200 美元。每次推理前先在事务中预留 1 美元，收到匹配模型、处理层级和有效用量后改记估算值。失败且无可靠用量时保留预留金额。不同工作副本不会共享这个账本。

这个上限只约束当前目录的脚本。它看不到赠金余额、订阅周期、其他客户端消费或实际扣款。若使用[订阅赠送的 API 额度](https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions)，赠金耗尽后可能接着使用已购买的余额。不要将本地估算当成账单保证。

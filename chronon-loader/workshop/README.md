# Chronon Loader Demo 3 · 百万线工坊

这是一个可以反复进入的本机生存服。用原版 Java 1.21.1 客户端连接，无需安装客户端模组。四个 Chronon 模组分别提供两台压机、断路器、观察器和出货口。

## 第一次玩

1. 双击安装目录下的 `Start Chronon.cmd`。等到 `LIVE ready`，多人游戏直连 `127.0.0.1:25576`。与 Demo 2 同端口，二者同时使用时可运行 `python live.py --port 25579`。只允许本机离线身份，请勿转发端口。
2. 出生点旁边的木桶 `4 -60 7` 有圆石、铁镐、漏斗和木桶。把圆石放进 A 的 **COBBLE IN**。A 的金块在 `7 -60 4`，拉杆断电时每八刻消耗一块普通圆石，产物在 **STONE OUT**。B 在 z=10，有 16 块圆石，通电停机。可以接漏斗、观察比较器和灯。
3. 聊天栏输入 `/chronon cluster`，开始百万条双栈生产线。前十万条在开头暂停八刻。第一条线的产物会进 **FLEET OUT** 木桶 `8 -60 7`。取出石头盖东西，或者在桶底接漏斗。木桶旁边的拉杆只管出货，通电后停止出货，已生产的库存保留。
4. 输入 `/chronon watch 155648`，把出货口切到第 155648 号线。给 A 通电，比较 `/chronon line 155648` 和 `/chronon line 155649`。前者暂停生产，后者继续。已有库存仍可出货。用 `/chronon` 查看全局进度。编号从 0 开始。切换目标后，A 的暂停作用也跟着切换。
5. 在控制台输入 `stop`，等保存完毕并退出。下次开启继续上次的世界。离开玩家不会暂停服务器。进程关闭期间没有生产。

## 工坊规则和边界

- 新世界可任选 `/chronon demo`（同步）、`/chronon cluster`（连续十万条晚八刻）、`/chronon scatter`（每十条中的一条晚八刻）。这三条命令互斥。控制台还可用 `chronon start 61440 24` 等自定规模，最多百万条，每条 1 至 24 栈。
- 批次一次性**赠送模拟原料**，每栈 64 个。与 A、B 消耗真实圆石的配方分别记账。每条线的 reserve、supply、hopper、press、ready 和 sent 之和恒定。made 为全部产量，sent 为累计交给宿主的数量，ready 为当前线待领库存，changed 仅计偏离初始分组的线。
- 只有一个共享出货目标。每八刻至多交付一块，沿用原版容器交互，满桶、无桶或拉杆通电均不扣账。外部存入的物品归木桶，取走或退回都不重复结算。只合并无额外组件的普通石头。生产完成后可以继续领货。新命令不会覆盖活动批次或未领完的库存。只有控制台 `chronon retire <线数> <栈数>` 可在完成后明确放弃余量并开下一批，累计放弃数记作 retired。
- 坐标是固定的，金块只是标记。模组受信任，命令和选线是全服共享的。没有多人经济、防作弊、跨版本存档或第三方模组兼容保证。不要编辑保留的 `chronon:workshop` 命令存储。
- 停服后备份整个安装目录，尤其是完整 world。玩家、区块和账本分文件保存。强制退出或保存失败可能使三者不一致。启动器发现遗留的 `session.open` 会阻止重开。应从完整的干净备份恢复到新目录，勿只替换账本或直接删除标记。这项保护不保证掉电原子性。

## 从仓库另装一份

在[仓库说明](../../README.md)配置的本机 1.21.1 测试宿主、官方映射、已接受的 EULA 和 JDK 21 上构建。目录必须不存在。安装后不需要 NeoForge、Gradle 或仓库里的实验驱动器。保留 Python、JDK 和安装目录。

~~~powershell
python -S -X utf8 tools/loader_workshop.py .local/chronon-workshop
python -S -X utf8 .local/chronon-workshop/live.py --prepare
python -S -X utf8 .local/chronon-workshop/live.py --status
python -S -X utf8 .local/chronon-workshop/live.py
~~~

`--scan` 可回到同一存档格式的逐例计数实现。启动器校验版本、模组集合和文件哈希。安装器先独立编译宿主和测试，再以宿主 jar 为唯一模组编译依赖分别编译四个提供者。依赖顺序为 press → breaker → panel → outlet。API 3 仍属研究接口。使用 JDK 内部 ASM 和指定版本的映射，仅接管服务端 tickServer 返回前的同步阶段与命令注册。

[真实客户端与冷启动证据](../../experiments/177/README.md)

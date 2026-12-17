# Stone Line · 石料压机

这是[实验 48](../../experiments/48/README.md)的普通 NeoForge 内容模组，模组 ID 为 `stone_line`。源码与资源在 [src/main](src/main/)，运行时不依赖 Chronon。独立服已验证 Minecraft 1.21.1、NeoForge 21.1.228、Java 21。它是迁移和验证用的样例，尚未发布，未实测客户端或整合包。

## 组装一条线

在已装此模组的测试世界用 `/give @s stone_line:press` 取得压机，也可用 `/setblock ~ ~ ~ stone_line:press` 放置。没有合成配方或操作界面。竖直排列如下。

```text
输入木桶      放入普通圆石
向下的漏斗
石料压机      旁边放红石块供电
输出木桶      给石头留空位
```

单槽只接收从上方插入、没有附加组件的圆石。先投料，等漏斗送入后再通电，注意不要锁住漏斗。每个有料且通电的服务端方块实体刻累加一步，断电保留进度。满八步时向下方木桶输出一块普通石头并消耗一块圆石。出料受阻时保留原料与八步进度。随区块保存输入和进度，没有离线补产。

[StonePress.java](src/main/java/example/line/StonePress.java) 在有出料空间时派发可取消的 `StonePress.Before`。监听器返回后重新确认压机、原料、进度、供电、木桶和空位。取消或复查不通过时保留待处理状态，在后续满足条件的刻重试。成功更新库存并归零进度后派发 `StonePress.Finished`。外部直接改写库存、异常退出或任意监听器副作用没有通用回滚保证。

## 单独构建

按[实验环境](../../experiments/48/method.md)准备 JDK 21 和本地 NeoForge 依赖，从仓库根目录运行，输出目录须为新路径。

```powershell
python -S -X utf8 tools/line48_runs.py .local/new48mod --build-only
```

普通模组为 `.local/new48mod/stone-line.jar`。这条命令只编译普通模组，不启动游戏。观察器和故障副本由另一组实验命令生成。观察器会改写测试世界并自动关服，只能用于一次性实例。

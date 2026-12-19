# 221 · Demo 10 原版客户端工坊

[安装与按键](../../chronon-loader/client/README.md) · [安装器](../../dist/chronon-installer-1.21.1-demo10.jar) · [自动化](../../tools/client_smoke.py) · [服务端工坊](../../chronon-loader/factory/README.md)

## 问题

原版 Minecraft Java 1.21.1 能否在不增加网络协议的条件下，使用一个游戏内界面配置主备发电、切换配方、查看库存并控制跨区块双仓出货？这是功能与交互验证，不用于估算服务端延迟或容量。

## 实机结果

2026 年 12 月 20 日，Windows 11 与 JDK 21.0.9。三次使用同一安装器在独立目录生成 **1.21.1-Chronon-Demo10**，每次通过版本清单装配 55 个库，覆盖首次加载、进服和普通聊天。加载和游玩阶段的可见 GLFW 窗口句柄保持一致。帧数是当次加载期间绘制沙漏的次数。

| 服务器 | 加载帧 | 工坊回执 | 观察 |
|---|---:|---:|---|
| [Demo 10](demo10/smoke.json) | 94 | 19 | [界面实拍](demo10/workshop.png) · 主备电源、配方、双仓分送、过滤提货、直出与冷启 |
| [Demo 9](legacy/smoke.json) | 70 | 6 | [旧服界面](legacy/workshop.png) · 启用 `--wave` 加入，改石砖配方并查货，换回原版队列冷启 |
| [原版专用服](vanilla/smoke.json) | 89 | 0 | [按 K 后的本地提示](vanilla/workshop.png) · 无工坊命令树，普通聊天正常 |

![双仓分送后的实际游戏画面](demo10/workshop.png)

在 0 号线选择仅加工圆石，主电源 3，备用 0。3 号西桶放 4 份煤，0 号西桶放 3 份煤、3 块圆石和 2 块深板岩圆石。最终主电源剩 4，备用剩 12，2 块深板岩圆石未加工。0 与 4 号仓的 7 号位各有 2 块、1 块石砖，下一仓为 4。切到 2 号口按石砖过滤提货，两仓均归零，在 `8 -60 2` 东桶读到 3 块石砖。恢复 2 号直出，正常停服并冷启，确认 0 号配方、电源、双仓规则和东桶内三件实物。

安装器 SHA-256 为 `fe5f54f813454af6949b3b9b6595765b763fec64fe61c5d5384a0a9a34d6f3ad`，内嵌启动库为 `ad21b494aee3554793f538034099a5cc61b82dd04366cab19c84b70f84001aec`。两次构建逐字节一致。[逐文件摘要](sha256.json)覆盖源码、工具、安装器和实测记录。离线测试还检查了 55 项协议条件、沙漏循环与静止模式、和 Demo 9.1 共存、冲突库、改过的版本清单、已有同名版本，以及保留隔离存档再重装。

## 实现

[入口](../../chronon-loader/client/src/Bootstrap.java)保留原版启动参数。游戏初始化时的渲染队列沿用 Demo 9.1 的沙漏，同时注册一个独立 [KeyMapping](../../chronon-loader/client/minecraft/ChrononKey.java)。启动时已占用的按键保留原绑定。没有替换 GLFW 回调、登录、标题页或世界渲染器。

按 K 后检查所连服务器发来的 Brigadier 命令树。需要同时有 `chronon` 下的 grid、line、recipe、stock、supply 和 direct，双仓另需 dispatch、split 和 collect。缺少基本命令时只给本地提示。兼容服打开一个原版 [Screen](../../chronon-loader/client/minecraft/ChrononScreen.java)，通过原版 sendCommand 发送命令。关闭后不轮询。用户在界面内先看命令预览，再确认写操作。切换过滤、输入数字和取消预览本身不会改动机器。

[回执解析](../../chronon-loader/client/src/Workshop.java)仅在等候响应时接收新出现、无签名、带原版系统消息标记且内容为纯字面的 `[Chronon] ` 消息。检查命令种类、编号、地址、容量、计数、主备电量与待确认配置。读数来自各条独立回执，不能拼成同一刻快照。命令树与消息文本不认证服务器身份，授权和副作用仍取决于所连接的服务器。没有请求序号，超时后同参数的旧响应可能与新查询混淆。6 秒未收到完整响应只提示刷新，写操作不重试。

适配器按固定 1.21.1 游戏 JAR 和 Brigadier 1.3.10 编译。构建只重定位自己的四个适配类，分发包不含原版类、库或游戏资源。聊天消息列表依赖该版原版字段名，客户端不宣称跨版本可用。

## 复核方式

Windows 11、JDK 21、本地已接受 EULA 的测试服、1.21.1 离线缓存和原版资源。使用独立临时目录、新建 Windows 桌面和本机回环端口，按键仅投递给该进程的 GLFW 窗口。启动脚本直接装配生成清单中的库与入口，使用隔离测试玩家。复测请选择新的输出目录。

~~~powershell
python -S -X utf8 tools/client_installer.py --check
python -S -X utf8 tools/test_client_installer.py
python -S -X utf8 tools/client221_report.py
java "-Djava.awt.headless=true" -cp dist/chronon-installer-1.21.1-demo10.jar chronon-loader/client/tests/GlassTest.java
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/client_smoke.py $mc $jar $version --output .local/221-game
python -S -X utf8 -u tools/client_smoke.py $mc $jar $version --legacy --port 25622 --output .local/221-legacy
python -S -X utf8 -u tools/client_smoke.py $mc $jar $version --plain --port 25623 --output .local/221-plain
~~~

`--install-only` 可将验证限制为安装与重装。测试不会登录任何玩家账号。未验证实际启动器对新版本的自动扫描、依赖修复、在线登录或跨版本升级。

## 复核边界

按键通过独立 Windows 桌面中的游戏窗口触发。原料和燃料由控制台放入原版桶，控制台还负责调整时间、镜头和只读检查。配方、主备电源、分送、过滤提货和恢复直出均由工坊屏操作。测试检查预览与取消期间没有新增服务端命令回执，原版聊天入口在关闭工坊后仍可使用。鼠标点击路径共用同一操作函数，自动化仅覆盖了键盘。截图来自游戏自带 F2，没有拼接或重绘。

[离线核对器](../../tools/client221_report.py)逐条比较保存的系统消息，并检查安装器、启动库、帧缓冲摘要和测试标记。它无法单靠消息重建桶内物品，物理库存检查与冷启需要上面的实服复测。记录中 `installer`、`entry`、`server` 与 `framebuffer` 使用 SHA-256。带 Chronon 的 `server` 指服务端宿主 JAR，纯原版的该项指启动参数文件。原版客户端和资产字段沿用启动清单的 SHA-1。

第一轮验证将游戏窗口创建前的临时 GLFW 句柄计为窗口更换，已改为观察可见游戏窗口。另一次 Tab 录入主电源时，实际修改了容量，控制台仍显示 `supply=0(0)/0(0)`。已固定 Tab 向前切换，改用 `supply=3(0)/0(0)` 和投料后的两块电池余量独立复核。原有安装器和沙漏的两处版本小字也已改为共用同一版本号。

# Chronon Loader · Demo 9 客户端预览

[双击安装器](../../dist/chronon-installer-1.21.1-demo9.jar) · [Windows 启动脚本](../../dist/Install%20Chronon.cmd) · [开始玩双电源铜管工坊](../power/README.md) · [源码](src/)

![客户端安装器](installer.png)

## 安装与游玩

1. 准备 Java 21 和能启动 Minecraft Java 1.21.1 的游戏目录。关闭启动器，双击安装器 JAR。Windows 没有关联 JAR 时，把同目录的 `Install Chronon.cmd` 和 JAR 放在一起，双击脚本。
2. 选择包含 `versions` 和 `libraries` 的 `.minecraft`，点击安装。优先复用原版 1.21.1 或 NeoForm 缓存里的匹配文件。允许下载时才会去 Mojang 补齐指定的版本清单和客户端，核验 SHA-256。原版依赖和资源由启动器管理。
3. 重新打开启动器，刷新版本列表，选 **1.21.1-Chronon-Demo9**。建议给新版本开启版本隔离。安装器不改账号配置、已有版本、存档、主机列表或模组目录。启动器如果要求新建启动配置，请选这个版本并指定单独的游戏目录。
4. 看到时子沙漏后进入游戏。要玩工坊，另行启动 [Demo 9 服务端](../power/README.md)，多人游戏直连 `127.0.0.1:25580`，进服输入 `/chronon panel`。游戏内用 `/chronon grid 0` 检查第一台发电机。服务端控制台输入 `stop` 保存后退出。

这是预览版。客户端启动库显示约 4.8 秒的独立沙漏窗口，同时将原参数交给原版入口。它不读取登录信息，不改游戏 JAR。需要静态画面时加 JVM 参数 `-Dchronon.still=true`，隐藏窗口用 `-Dchronon.noSplash=true`。沙漏不会等待服务器启动，无法表示实际加载进度。工坊、模组调度和存档仍在专用服。单人游戏没有 Chronon 工坊。没有 NeoForge 或 Fabric 模组兼容层。

## 档案与卸载

- 新版本写入 `versions/1.21.1-Chronon-Demo9`。仅生成同名的 JSON 和 JAR。重复安装会停止。同目录若有启动器后来写入的存档、配置和截图，请先单独备份。
- 启动库为 `libraries/dev/chronon/chronon-client/0.9.0/chronon-client-0.9.0.jar`。已有内容不同的同名库会阻止安装。同一份库可以复用。安装中断时可能留下已核验的库。
- 要移除版本，先退出游戏和启动器，把新版本目录移到游戏目录之外妥善保留。核实无其他版本引用后才移走上面的库文件。刷新启动器。仍可用原版客户端直连本机工坊。
- 分发物只包含 Chronon 自己编译的类与清单。遵循原版游戏授权并通过自己的启动器登录。

## 已验证范围

2026 年 12 月 20 日在 Windows 11 和 JDK 21.0.9 测试。安装器 SHA-256 为 `fab94a7196bef07d3848783c07f7b73938b063a16df07647a2c96b5f1da5eae5`，不包含原版 JAR。两次构建结果相同。空缓存从 Mojang 拉取清单和客户端、离线缓存安装都通过。在独立桌面还用 Swing 触发了安装和完成按钮，并核对新版本的 JSON 与原版 JAR 摘要。改过的清单、冲突启动库和已有同名版本均被拒绝。对隔离版本做整目录移出与重装，原存档标记和启动器配置文件内容未变。

在独立 Windows 桌面加载新版本清单中的入口和 55 个库，测试工具代填本机测试玩家、游戏目录和直连参数。检测到沙漏窗口，随后检测到游戏窗口并加入启用 `--wave` 的 Demo 9，收到了电源状态和更换石砖配方的两条聊天回执。正常停服后换回原版队列，重新读取同一世界，配方仍为石砖。

还未验证 PCL、官方启动器或其他启动器的版本扫描、依赖修复和登录界面。测试程序直接调用生成的启动入口，未操作用户的启动器或游戏实例。当前没有额外标题页模组界面。

## 复核

离线安装要求本地有匹配的 1.21.1 版本文件。命令行的 `--offline` 只禁用安装器的下载，不影响登录。重建使用 JDK 21，运行时可指定 `JDK21` 或用 `--jdk` 指向相同 JDK。隔离测试另需 [216 的本机环境](../../experiments/216/README.md)。测试只会启动临时客户端和临时服务端。

~~~powershell
java -jar dist/chronon-installer-1.21.1-demo9.jar --install D:\Games\.minecraft --offline
python -S -X utf8 tools/client_installer.py --check
python -S -X utf8 tools/test_client_installer.py
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/client_smoke.py $mc $jar $version
~~~

[构建](../../tools/client_installer.py) · [安装和握手验证](../../tools/client_smoke.py) · [时子沙漏](../../docs/identity/README.md)

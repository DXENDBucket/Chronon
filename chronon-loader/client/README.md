# Chronon Loader · Demo 9.1 客户端预览

[双击安装器](../../dist/chronon-installer-1.21.1-demo9.jar) · [Windows 启动脚本](../../dist/Install%20Chronon.cmd) · [开始玩双电源铜管工坊](../power/README.md) · [源码](src/)

[4.8 秒宽屏动画预览](loading.mp4) · [静态安装界面](installer.png) · [原始沙漏概念动画](../../docs/identity/README.md)

![在真实游戏窗口读取的加载画面，进度 48%](loading.png)

加载画面含高对比黑白交换和局部闪烁。JVM 参数 `-Dchronon.still=true` 让沙漏保持静止，进度仍然更新。用 `-Dchronon.noSplash=true` 可以直接使用原版加载画面。上图是隔离客户端的实际帧缓冲。视频由同一绘制器按每秒 60 帧导出，进度条用均匀推进演示。

## 安装与游玩

**已装 Demo 9 的玩家也要重新运行新版安装器**，安装到同一个游戏根目录即可。新旧版本并存，旧版仍使用独立小窗。工坊服务端继续用 Demo 9。

1. 准备 Java 21 和能启动 Minecraft Java 1.21.1 的游戏目录。关闭启动器，双击安装器 JAR。Windows 没有关联 JAR 时，把同目录的 `Install Chronon.cmd` 和 JAR 放在一起，双击脚本。
2. 选择包含 `versions` 和 `libraries` 的 `.minecraft`，点击安装。优先复用原版 1.21.1 或 NeoForm 缓存里的匹配文件。允许下载时才会去 Mojang 补齐指定的版本清单和客户端，核验 SHA-256。原版依赖和资源由启动器管理。
3. 重新打开启动器，刷新版本列表，选 **1.21.1-Chronon-Demo9.1**。建议给新版本开启版本隔离。安装器不改账号配置、已有版本、存档、主机列表或模组目录。启动器如果要求新建启动配置，请选这个版本并指定单独的游戏目录。
4. 看到时子沙漏后进入游戏。要玩工坊，另行启动 [Demo 9 服务端](../power/README.md)，多人游戏直连 `127.0.0.1:25580`，进服输入 `/chronon panel`。游戏内用 `/chronon grid 0` 检查第一台发电机。服务端控制台输入 `stop` 保存后退出。

## 何时出现

游戏创建自己的 GLFW 窗口后，Chronon 在首次资源加载时接入。加载结束后，标题页或直连的游戏沿用同一个窗口。JVM 刚启动、原版创建窗口之前没有 Chronon 画面。4.8 秒只是动画循环时长，不会强制等待播完。

[NeoForge 1.21.1 的窗口补丁](https://github.com/neoforged/NeoForge/blob/1.21.1/patches/com/mojang/blaze3d/platform/Window.java.patch)与 [FML 4.0 的 DisplayWindow](https://github.com/neoforged/FancyModLoader/blob/4.0/earlydisplay/src/main/java/net/neoforged/fml/earlydisplay/DisplayWindow.java)允许移交提前创建的窗口。Chronon 目前让 Minecraft 自己创建窗口，在 [RenderSystem 渲染队列](minecraft/ChrononQueue.java)中仅替换尚未开始绘制的首次 [LoadingOverlay](minecraft/ChrononOverlay.java)。保留原版资源加载对象、完成回调、失败处理和退出时机，读取原版平滑进度。进入游戏后不接管资源包重载。游戏 JAR 保持不变。安装器和游戏复用 [Glass](src/Glass.java) 的几何投影、五层残影、沙粒运动与从下向上的反相条纹。

工坊、模组调度和存档仍在专用服。单人游戏没有 Chronon 工坊。没有 NeoForge 或 Fabric 模组兼容层。

## 档案与卸载

- 新版本写入 `versions/1.21.1-Chronon-Demo9.1`。仅生成同名的 JSON 和 JAR。重复安装会停止。同目录若有启动器后来写入的存档、配置和截图，请先单独备份。
- 启动库为 `libraries/dev/chronon/chronon-client/0.9.1/chronon-client-0.9.1.jar`。已有内容不同的同名库会阻止安装。同一份库可以复用。安装中断时可能留下已核验的库。
- 要移除版本，先退出游戏和启动器，把新版本目录移到游戏目录之外妥善保留。核实无其他版本引用后才移走上面的库文件。刷新启动器。仍可用原版客户端直连本机工坊。
- 分发物只包含 Chronon 自己编译的类与清单。遵循原版游戏授权并通过自己的启动器登录。

## 已验证范围

2026 年 12 月 20 日在 Windows 11 和 JDK 21.0.9 测试。安装器 SHA-256 为 `64ca4210bf8ba36cd82f9f3aedebd77ea573cbb7f02cf3cb8b5d1a3a305961fd`，不包含原版 JAR。两次构建结果相同。本轮检查离线缓存安装与旧版本共存。在独立桌面还用 Swing 触发了安装和完成按钮，并核对新版本的 JSON 与原版 JAR 摘要。改过的清单、冲突启动库和已有同名版本均被拒绝。对隔离版本做整目录移出与重装，原存档标记和启动器配置文件内容未变。

在独立 Windows 桌面加载新版本清单中的入口和 55 个库，测试工具代填本机测试玩家、游戏目录和直连参数。加载与进服全过程只有同一个 GLFW 游戏窗口，记录到 74 帧加载画面。加入启用 `--wave` 的 Demo 9，收到了电源状态和更换石砖配方的两条聊天回执。正常停服后换回原版队列，重新读取同一世界，配方仍为石砖。

在原始方形画布上，以相同的时间点对照 HTML 导出的 288 帧 1280×1280 图像，逐像素灰度的平均绝对误差约为 0.082 / 255，单帧平均误差最大为 0.218 / 255。比较使用压缩为 MP4 之前的帧，未叠加游戏的文字与进度条。另验证停用动画后原版资源载入成功。

还未验证 PCL、官方启动器或其他启动器的版本扫描、依赖修复和登录界面。测试程序直接调用生成的启动入口，未操作用户的启动器或游戏实例。当前没有额外标题页模组界面。

## 复核

离线安装要求本地有匹配的 1.21.1 版本文件。命令行的 `--offline` 只禁用安装器的下载，不影响登录。重建使用 JDK 21 和固定的 1.21.1 客户端作为编译依赖，默认查找 NeoForm 缓存，可用 `--client` 指定原版 JAR。只将 Chronon 自己的适配类移到独立包，避免与原版签名包混用。运行时可指定 `JDK21` 或用 `--jdk` 指向相同 JDK。隔离测试另需 [216 的本机环境](../../experiments/216/README.md)。测试只会启动临时客户端和临时服务端。

~~~powershell
java -jar dist/chronon-installer-1.21.1-demo9.jar --install D:\Games\.minecraft --offline
python -S -X utf8 tools/client_installer.py --check
python -S -X utf8 tools/test_client_installer.py
java "-Djava.awt.headless=true" -cp dist/chronon-installer-1.21.1-demo9.jar chronon-loader/client/tests/GlassTest.java
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/client_smoke.py $mc $jar $version
~~~

[构建](../../tools/client_installer.py) · [安装和握手验证](../../tools/client_smoke.py) · [时子沙漏](../../docs/identity/README.md)

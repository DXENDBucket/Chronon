# Chronon Loader · Demo 10 客户端

[双击安装器](../../dist/chronon-installer-1.21.1-demo10.jar) · [Windows 启动脚本](../../dist/Install%20Chronon%20Demo10.cmd) · [双仓工坊](../factory/README.md) · [源码](src/)

进服后按 **K** 打开工坊。顶栏用左右箭头切换编号，也可直接点数字输入 0 到 1023。上半屏读取该号生产线的配方、储电、主备电源和七项物料，下半屏控制同号端口并查看两个仓位。端口改过物流路由时，请按实际生产线编号查料。

![工坊实机画面。主电源剩 4，备用电源剩 12。双仓各有两块和一块石砖](../../experiments/221/demo10/workshop.png)

## 第一次分送

1. 连入本机 Demo 10，按 K 查看 0 号。保留 A 仓 0、B 仓 4、仓位 7、容量 8。选 **分送**，先看屏幕底部的 `/chronon split 0 0 4 7 8`，确认后才发出命令。
2. 给 0 号西桶放煤和圆石。按 **R** 刷新，观察电量、在制品和两个仓位。橙色为石砖，青色为深板岩砖。悬停查看精确件数。下一仓表示服务器查询时的选择，红石、库存和铜缆都可能改变下次结果。
3. 切到 2 号，保留同一组仓号和仓位，选 **提货** 并确认。到 2 号东桶拿砖。可以先点过滤按钮再选提货，单独切换过滤只会编辑草稿。选 **直出** 并确认会清掉该口已有的出货规则。

| 操作 | 键盘 |
|---|---|
| 打开、关闭 | K。Esc 先取消当前编辑或命令预览，再关闭 |
| 选择生产线与同号端口 | 左、右方向键。Tab 切换输入框，数字覆盖，Enter 应用 |
| 更新读数 | R 查电网、生产线和双仓规则。I 按填写的 A、B 与仓位查库存 |
| 选择配方 | 1 自动，2 石砖，3 深板岩砖，4 暂停投料 |
| 切换主备电源 | 编辑两个电源编号后按 M。相同编号表示单电源 |
| 操作出货规则 | J 分送，F 切换过滤，H 提货，X 直出 |
| 确认写入 | 查看将发送的完整命令后，按 Enter 或点确认 |

每次进服都从关闭状态开始。没有周期轮询。K 只在游戏中响应，打开前核对服务端声明的命令树。只有打开、切号、手动查询和确认写入才会发命令。原版聊天保留全部回执，未收到完整回执时请刷新再决定是否重试。生产、交易与时间推进都不会因为打开面板暂停。

每条读数来自对应的服务端系统消息，几条消息可能来自不同刻。“最近回执”只说明最后一条消息距今多久。刷新会用服务器配置覆盖编辑值，查库存只更新两个仓的余额。电池有余电也可能因断线或红石而无法供电。双仓未启用时，端口仍可能存在单仓规则，请用 `/chronon port 编号` 确认。

[Demo 10 安装器预览](installer10.png) · [Demo 9.1 的 4.8 秒宽屏动画](loading.mp4) · [原始沙漏概念动画](../../docs/identity/README.md)

![在真实游戏窗口读取的加载画面，进度 48%](loading.png)

加载画面含高对比黑白交换和局部闪烁。JVM 参数 `-Dchronon.still=true` 让沙漏保持静止，进度仍然更新。用 `-Dchronon.noSplash=true` 可以直接使用原版加载画面。上图是 Demo 9.1 隔离客户端的实际帧缓冲，Demo 10 沿用沙漏并改了右上角版本号。视频由同一绘制器按每秒 60 帧导出，进度条用均匀推进演示。

## 安装与游玩

新旧客户端可并存。[Demo 9.1 安装器](../../dist/chronon-installer-1.21.1-demo9.jar)和[原 Windows 脚本](../../dist/Install%20Chronon.cmd)继续保留。新版客户端连接 [Demo 9 服务端](../power/README.md) 时保留电网、配方、两次单仓查询和直出，隐藏分送与提货操作。

1. 准备 Java 21 和能启动 Minecraft Java 1.21.1 的游戏目录。关闭启动器，双击安装器 JAR。Windows 没有关联 JAR 时，把同目录的 `Install Chronon Demo10.cmd` 和 JAR 放在一起，双击脚本。
2. 选择包含 `versions` 和 `libraries` 的 `.minecraft`，点击安装。优先复用原版 1.21.1 或 NeoForm 缓存里的匹配文件。允许下载时才会去 Mojang 补齐指定的版本清单和客户端，核验 SHA-256。原版依赖和资源由启动器管理。
3. 重新打开启动器，刷新版本列表，选 **1.21.1-Chronon-Demo10**。建议给新版本开启版本隔离。安装器不改账号配置、已有版本、存档、主机列表或模组目录。启动器如果要求新建启动配置，请选这个版本并指定单独的游戏目录。
4. 另行启动 [Demo 10 服务端](../factory/README.md)，多人游戏直连 `127.0.0.1:25581`。仍可使用原版聊天命令。服务端控制台输入 `stop` 保存后退出。

K 在启动时已被占用会保留原按键。可用 JVM 参数 `-Dchronon.workshopKey=79` 改为未占用的 O 键，支持字母对应的 65 到 90，避免与上表操作键冲突。`-Dchronon.noWorkshop=true` 可关闭整个工坊界面，与沙漏开关独立。

## 何时出现

游戏创建自己的 GLFW 窗口后，Chronon 在首次资源加载时接入。加载结束后，标题页或直连的游戏沿用同一个窗口。JVM 刚启动、原版创建窗口之前没有 Chronon 画面。4.8 秒只是动画循环时长，不会强制等待播完。

[NeoForge 1.21.1 的窗口补丁](https://github.com/neoforged/NeoForge/blob/1.21.1/patches/com/mojang/blaze3d/platform/Window.java.patch)与 [FML 4.0 的 DisplayWindow](https://github.com/neoforged/FancyModLoader/blob/4.0/earlydisplay/src/main/java/net/neoforged/fml/earlydisplay/DisplayWindow.java)允许移交提前创建的窗口。Chronon 目前让 Minecraft 自己创建窗口，在 [RenderSystem 渲染队列](minecraft/ChrononQueue.java)中仅替换尚未开始绘制的首次 [LoadingOverlay](minecraft/ChrononOverlay.java)。保留原版资源加载对象、完成回调、失败处理和退出时机，读取原版平滑进度。进入游戏后不接管资源包重载。游戏 JAR 保持不变。安装器和游戏复用 [Glass](src/Glass.java) 的几何投影、五层残影、沙粒运动与从下向上的反相条纹。

工坊、模组调度和存档仍在专用服。单人游戏没有 Chronon 工坊。没有 NeoForge 或 Fabric 模组兼容层。

## 档案与卸载

- 新版本写入 `versions/1.21.1-Chronon-Demo10`。仅生成同名的 JSON 和 JAR。重复安装会停止。同目录若有启动器后来写入的存档、配置和截图，请先单独备份。
- 启动库为 `libraries/dev/chronon/chronon-client/0.10.0/chronon-client-0.10.0.jar`。已有内容不同的同名库会阻止安装。同一份库可以复用。安装中断时可能留下已核验的库。
- 要移除版本，先退出游戏和启动器，把新版本目录移到游戏目录之外妥善保留。核实无其他版本引用后才移走上面的库文件。刷新启动器。仍可用原版客户端直连本机工坊。
- 分发物只包含 Chronon 自己编译的类与清单。遵循原版游戏授权并通过自己的启动器登录。

## 已验证范围

Demo 10 的安装器摘要、游戏实测和验证边界见 [221 客户端记录](../../experiments/221/README.md)。旧版 Demo 9.1 的 SHA-256 仍为 `64ca4210bf8ba36cd82f9f3aedebd77ea573cbb7f02cf3cb8b5d1a3a305961fd`。

沙漏绘制器沿用 Demo 9.1。上轮在原始方形画布上，以相同的时间点对照 HTML 导出的 288 帧 1280×1280 图像，逐像素灰度的平均绝对误差约为 0.082 / 255，单帧平均误差最大为 0.218 / 255。比较使用压缩为 MP4 之前的帧，未叠加游戏的文字与进度条。

还未验证 PCL、官方启动器或其他启动器的版本扫描、依赖修复和登录界面。测试程序直接调用生成的启动入口，未操作用户的启动器或游戏实例。当前没有额外标题页模组界面。

## 复核

离线安装要求本地有匹配的 1.21.1 版本文件。命令行的 `--offline` 只禁用安装器的下载，不影响登录。重建使用 JDK 21、固定的 1.21.1 客户端和原版依赖 Brigadier 1.3.10。默认查找本地 Gradle 缓存，可用 `--client` 和 `--brigadier` 指定这两个 JAR。只将 Chronon 自己的适配类移到独立包，避免与原版签名包混用。运行时可指定 `JDK21` 或用 `--jdk` 指向相同 JDK。隔离测试另需 [216 的本机环境](../../experiments/216/README.md)。测试只会启动临时客户端和临时服务端。

~~~powershell
java -jar dist/chronon-installer-1.21.1-demo10.jar --install D:\Games\.minecraft --offline
python -S -X utf8 tools/client_installer.py --check
python -S -X utf8 tools/test_client_installer.py
python -S -X utf8 tools/client221_report.py
java "-Djava.awt.headless=true" -cp dist/chronon-installer-1.21.1-demo10.jar chronon-loader/client/tests/GlassTest.java
$lib = Join-Path $HOME ".gradle/caches/neoformruntime/artifacts"
$mc = Join-Path $HOME "Desktop/.minecraft"
$jar = Join-Path $lib "minecraft_1.21.1_client.jar"
$version = Join-Path $lib "minecraft_1.21.1_version_manifest.json"
python -S -X utf8 -u tools/client_smoke.py $mc $jar $version --output .local/demo10-qa
~~~

[构建](../../tools/client_installer.py) · [安装和握手验证](../../tools/client_smoke.py) · [时子沙漏](../../docs/identity/README.md)

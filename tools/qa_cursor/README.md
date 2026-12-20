# Windows 隐藏客户端的鼠标隔离

测试入口为 [live_client.Client](../live_client.py)。启动时在独立桌面创建子进程，并为这个子进程单独加载 [IsolatedCursor](IsolatedCursor.java)。手动安装的客户端和游戏目录没有变化。不要把该代理加入正常游玩的配置。

## 原因和处理

第 275 轮两名客户端位于隐藏桌面，用户仍报告鼠标被约束。实测 Windows 的 GetClipCursor 返回桌面中央 569 × 320 的矩形，桌面为 1280 × 800。对应缩放后的测试窗口。按反馈当次解除后恢复了全桌面。Windows [ClipCursor 文档](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-clipcursor)指出系统光标属于共享资源。[GLFW 3.3 输入说明](https://www.glfw.org/docs/3.3/input_guide.html#cursor_mode)说明禁用光标模式会管理光标位置。

针对本机 Minecraft Java 1.21.1 使用的 LWJGL 3.3.3，代理在游戏初始化前解析 GLFW 绑定，仅对测试 JVM 拦截光标模式、原始鼠标输入和光标跳转。窗口仍接收定向的测试按键和点击。检测不到两个匹配的原生调用点就拒绝启动。没有全局鼠标钩子、不反复解锁桌面，也不会改变其他程序设置。测试不覆盖真实鼠标视角、焦点或物理输入设备。未知库版本和直接调用其他原生输入库的模组需要另行验证。

## 复现

在仓库根目录运行 `python -S -X utf8 tools/test_qa_pointer.py`。测试绑定不打开原生窗口，验证应拦截的调用不进入下层，同时保留无关输入设置。另加载本机实际 GLFW 类验证字节码。第一次完整双客户端验证见[第 276 轮](../../experiments/276/README.md)。每个客户端会在其临时工作目录生成 qa-pointer.csv，记录拦截的操作类型与模式，不记录用户输入。[被动监视器](watch.py)只记采样次数、是否受限和最长采样间隔。未采到限制本身不能排除采样间隙的瞬态。

第 275 轮及以前的启动器代码按原字节保留在 live_client.py 前段。历史复核只在原始摘要、当前文件和其余文件均一致时识别这个版本。第 210、221 轮另有验证程序自身的固定版本，[历史核验](../qa_history.py)逐个列出修改前后两份脚本各自的摘要，其他改动拒绝通过。历史标签仅供离线复算，不用旧启动器跑游戏。新采集使用当前保护入口，启动前编译一次，代理只放在仓库 .local 下。

第 276、277、278 轮共 28 个客户端进程，分别记录 [6](../../experiments/276/guard.csv)、[24](../../experiments/277/guard.csv)、[8](../../experiments/278/guard.csv) 次锁定请求，合计阻止 38 次锁定与 76 次光标跳转。第 276 轮另有 [15,194 个系统范围采样](../../experiments/276/cursor.csv)，受限和错误均为零。后两轮只记录进程内拦截。

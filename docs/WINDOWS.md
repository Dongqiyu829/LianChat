# 信道 · Windows 单文件测试版

双击 **信道.exe** 即可启动。目标为 Windows 10/11 x64。只需复制这一个文件，客户端不需要 Python、Node、管理员权限或额外服务。已有 [Microsoft Edge WebView2 Evergreen 运行时](https://developer.microsoft.com/microsoft-edge/webview2/) 的电脑可直接使用，缺少时需从微软官网安装。程序不自动安装组件或设置开机启动。此构建没有 Authenticode 签名，请核对来源和校验值，勿关闭系统防护。

## 使用

- **连接**。填写可信服务器的 HTTPS 根地址。仅调试同机旧版服务时可填 http://127.0.0.1:8818 。没有预设主站。一个服务器对应一个独立来源，使用该站的邀请口令注册，或导入在同站导出的 .lian 加密账号备份。网页浏览器和桌面端不共享登录数据。
- **本机文件助手**。创建一个本机账号，设置至少 12 位的长密码。关闭后再打开需解锁。文件和笔记经加密后存储到本机 IndexedDB，不能跨设备同步。账号备份只包含凭据，无法恢复被清除的数据库。请另存重要文件，不要忘记密码。导出的文件为明文。
- **模拟聊天**。无需账号或网络。可在头像里切换模拟角色，查看不同成员收到的内容。模拟身份不受密码保护，只可使用模拟数据。退出整个窗口后，下次进入演示时重新创建演示数据库，不提供安全擦除保证。离线模式不支持通话。
- **锁定**。点击头像中的锁定按钮或按 Ctrl + Shift + H 返回首页。最小化不会锁定账号。再次启动会唤回已有窗口。

## 数据和安全

程序在当前 Windows 用户的 `%LOCALAPPDATA%\LianChat\Windows\Profile` 中存储 WebView2 数据。内部路径和 .lian 格式保留原名以兼容已有账号。安装目录不存放聊天或密钥。复制 EXE 不会复制账号。首页只记住最近一次输入的站点地址。

可执行文件内置页面、脚本、图标和 OpenPGP.js，在内存中按需解压。首页、模拟、本机助手分用三个保留的 .invalid 来源。客户端不启动 HTTP 服务。联网模式在受控窗口中加载内置前端，按白名单开放服务器 API，限制跨来源导航、弹窗和权限，禁用原生对象桥、网页消息桥和密码自动保存。语音使用 WebRTC，需要麦克风权限。运行时组件可能独立进行系统网络活动。详见[安全边界](SECURITY.md)。

保留系统 WebView2 的进程隔离。最小化时对支持的运行时请求低内存模式，恢复窗口后切回正常模式。客户端不会为省内存暂停通话或消息同步。

## 开发者构建

在 Windows x64 安装 Visual Studio 2022 的 C++ 桌面工具和 Windows SDK。构建脚本使用 Python 3.12 标准库下载并校验固定版本的微软 WebView2 SDK，然后调用 MSVC。编译结果位于 `windows/bin/信道.exe`。本地配置文件、演示账号和测试工具均不打包。

```powershell
python windows/build.py
Get-FileHash -LiteralPath 'windows/bin/信道.exe' -Algorithm SHA256
```

测试需要 Edge、WebView2、Python、Waitress、Playwright 与 psutil。关闭当前运行的信道实例，并确保本机 8818 端口可用。测试只使用独立临时配置与模拟账号。桌面自动化仅为测试进程临时启用本地调试端口与模拟音频，正常启动不带这些参数。

```powershell
python -m pip install -r requirements.txt
python -m pip install playwright psutil
python tests/windows_startup.py
python tests/windows_smoke.py
```

## 0.1.0-beta.2 本机验收

此份 x64 文件为 385024 字节（376 KiB），不包含系统 WebView2 运行时和用户数据。SHA-256 为 `8373d476bfb4c34a5e8a6dca63b81fd386ecd1e9d6b4dca84fea9e49a58cc396`。其他构建环境产物可能不同。

- 在只含 EXE 的中文空格路径运行，目标进程 PATH 仅含 System32。三轮启停未加载 Python DLL，未观察到进程树监听 TCP。多次启动只保留一个窗口。
- 隐藏窗口测量，三次到首页开始导航约 0.31–0.42 秒，不等同于首次完整绘制。主程序工作集约 19 MiB。含 WebView2 的进程树私有提交量约 211–214 MiB。进程树私有驻留内存约 68–70 MiB，模拟最小化两秒后约 56–58 MiB。提交量与驻留量不可相加。这些样本不代表峰值或其他电脑表现。
- 已验证模拟角色切换、错误密码、重启恢复本机笔记与文件、下载至临时目录、桌面与网页双向加密消息、256 KiB 文件逐字节核对及模拟语音。通话中模拟最小化和恢复后，音频播放时间继续前进。
- 尚未做独立安全审计、实体麦克风音质、长时运行、不同 Windows 版本矩阵、真实公网服务器和 TURN 验收。只用于非敏感测试。

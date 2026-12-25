# 信道 · 0.1.0-beta.3

一款面向熟人小组的轻量自托管通讯工具。私聊、固定成员群聊和文件传输助手共用一个界面。浏览器端签名和加密，服务端负责转发、权限检查和存放密文。

**测试版。请只用模拟账号与非敏感文件。** 尚无独立安全审计。没有官方公共服务器，也没有上架应用商店。

[Windows 单文件版](docs/WINDOWS.md) · [集成接口](docs/INTEGRATION.md) · [安全边界](docs/SECURITY.md) · [测试记录](docs/TESTS.md) · [第三方许可](docs/THIRD_PARTY.md)

![模拟群聊](docs/desktop.png)

[查看手机布局](docs/phone.png)

## Windows 单文件版

从 [GitHub 预发布页](https://github.com/Dongqiyu829/LianChat/releases/tag/v0.1.0-beta.3) 下载 Windows x64 版 **信道.exe**，核对[校验值](docs/WINDOWS.md)后双击打开。通用版约 383 KiB，需要系统的 [WebView2 运行时](https://developer.microsoft.com/microsoft-edge/webview2/)。无需 Python、管理员权限、浏览器插件或本机服务器。此测试版尚未签名，请勿关闭系统防护。

- 通用版填写可信 HTTPS 站点地址，可选「启动时连接此服务器」。主站版首次打开会直达该站的注册或解锁界面。选择「切换服务器或离线使用」即可返回首页。
- 分享时只需发送信道.exe。新用户加入已部署的服务器时，另行提供邀请口令。不要发送自己的 .lian 账号备份或本地密码。
- 新版本仅在应用内提示。用户可自行前往 [GitHub 发布页](https://github.com/Dongqiyu829/LianChat/releases) 下载。应用不会下载或安装更新包。
- 选「本机文件助手」可加密保存本机文件与笔记，不联网同步。请记住密码，另存重要文件。
- 选「模拟聊天」可直接体验，关闭窗口后重置。按 Ctrl + Shift + H 返回首页。
- 首次使用桌面版时，原网页账号需要在相同服务器导入 .lian 备份。

部署后，站点所有者可在构建机运行「生成主站版.cmd」打包。构建和验收见 [Windows 说明](docs/WINDOWS.md)。下方 Python 步骤只用于运行独立服务端。

## 浏览器与本机服务试用

Windows 已安装 Python 3.12 时，解压 Windows-Python312 服务端压缩包，双击 **Start-Demo.cmd**。保留终端，浏览器会打开 http://127.0.0.1:8817 。按 Ctrl+C 停止。

- 在「周末漫游计划」下载示例文件，或拖入自己的测试文件。也可以用文件夹按钮选择文件。
- 在同一个浏览器再开一个标签页，在头像或设置里切换为「林夏」，试试互发消息和语音。语音会请求麦克风权限。手机布局先点左上角返回，再打开设置。
- 搜索覆盖会话名称和已加载消息。在会话间切换可保留输入草稿，刷新会清空草稿。桌面 Enter 发送，Shift + Enter 换行。
- 模拟环境使用独立的临时数据库。模拟身份仅供调试，能互相切换，切勿放入真实资料或开放到网络。

### 从源代码运行

需要 Python 3.12，客户端无构建步骤。仓库已包含固定版本的 OpenPGP.js。Windows 源码包首次运行也需要安装 Waitress。

```sh
python -m pip install -r requirements.txt
python server.py --demo --open
```

启动持久化的本机实例可双击 **Start-Private.cmd**，或执行 `python server.py --open`。默认仅监听 http://127.0.0.1:8818 ，邀请口令由终端显示，重启后会更换，已有账号不受影响。

1. 输入唯一显示名称、邀请口令和至少 12 位的本地解锁密码。使用强随机密码并保存在密码管理器中。
2. 创建后打开设置，立即导出加密的 .lian 备份。密码无法重置。第二台设备在同一站点导入备份即可同步会话和文件助手。每个浏览器配置在每个站点保存一个当前账号。
3. 让好友在同一站点另外注册账号。本机试用可用独立浏览器配置。点「＋」选择一人私聊或多人建群。通过可信渠道核对会话详情中的指纹和成员。
4. 离开设备时点「锁定账号」。清除站点数据或换账号前先备份。

## 三端与独立服务器

Windows 使用信道.exe、Edge 或 Chrome，Android 使用 Chrome，iOS 使用 Safari。手机打开受信任的 HTTPS 站点，可添加到主屏幕。目前没有 APK 或 IPA，手机只有移动尺寸模拟测试。

站点首页就是登录入口。用户可以用同一份软件搭建主站和独立站，分别使用不同的 HTTPS 域名、数据卷、邀请口令和密钥。设置里的「连接其他服务器」只打开目标站点。无跨站帐号登录、消息桥接或身份同步。单个浏览器中可用独立标签页同时打开不同站点。

| 能力 | 测试版范围 |
| --- | --- |
| 私聊与群聊 | 文本、表情、文件，固定 2–12 人。成员改变时创建新群 |
| 文件助手 | 本人跨设备同步。每个文件最大 8 MiB，每个账号的上传密文配额 256 MiB |
| 语音 | 双人和最多 4 人的前台 WebRTC 通话，可静音、挂断。跨网可能需要 TURN |
| AI 与服务 | 私聊无 AI。群审核关闭，未接入模型。静态服务入口默认空，仅在设置展示 |
| 资源 | 原生 HTML、CSS、JS，核心静态文件约 146 KiB gzip。Python + Waitress + SQLite 单进程服务端 |

未提供视频、后台来电推送、自动删档、设备撤销或密码找回。消息依靠轮询同步，聊天页需要联网。服务器默认最多 200 个账号，适合受信小组试用。

## HTTPS 自托管

准备独立测试域名、解析记录和一台安装 Docker Compose 的机器。确保 80 和 443 端口可以被 Caddy 使用。不要开放内部 8818 端口。

在仓库根目录执行下列命令，先将示例域名替换为自己的域名。生成的 deploy/.env 要保密，勿提交。

```sh
cd deploy
umask 077
printf 'LIAN_HOST=chat.example.org\nLIAN_INVITE=%s\n' "$(openssl rand -hex 32)" > .env
docker compose -p lian-test up -d --build
```

访问 https://chat.example.org 并使用 .env 中的 LIAN_INVITE 注册。请单独安全地交付邀请口令。撤销注册链接可更换口令并重建 relay 容器。不同部署应使用不同的 Compose 项目名称和主机或独立反向代理。每个站点必须有自己的数据目录，已有数据库会校验来源。

- 持久数据在 accounts 卷中。备份时先停 relay，再备份整个数据卷。保留原域名和数据库内的实例标识。账号备份由用户独立保管。
- 语音需要时自行部署支持共享密钥临时凭据的 TURN。将 TURN_URL 和至少 32 字符的 TURN_SECRET 写入 deploy/.env。示例地址为 `turns:turn.example.org:5349?transport=tcp`。共享密钥只给中继服务端与 TURN，客户端仅获取短期凭据。
- 可选 SERVICE_TITLE 和 SERVICE_URL 详见[集成接口](docs/INTEGRATION.md)。不要在日志记录 Authorization、注册请求体或完整密钥。公网试验前需自行限制入口流量、硬盘用量和访问范围。
- 结束测试执行 `docker compose -p lian-test down`，不要添加删除卷的参数。此模板尚未在 Docker、真机或公网 TURN 上验收。

## 开发

运行 `python -m unittest discover -s tests -v`、`node --test tests/crypto.test.mjs tests/releases.test.mjs` 和 `python mock_partner.py`。浏览器测试和打包见[测试记录](docs/TESTS.md)。

自有代码采用 [MIT](LICENSE)。安全问题请通过 GitHub 的私密漏洞报告功能提交（如已启用）。请勿在公开 Issue 上传聊天内容、账号备份、密钥或真实服务地址。

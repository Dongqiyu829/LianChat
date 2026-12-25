# 信道测试记录

Windows 单文件版和 0.1.0-beta.3 结果见 [Windows 验收](WINDOWS.md)。

## 0.1.0-beta.3

Python 11 项通过，覆盖主站地址校验、拒绝重定向、服务器隔离、成员权限、恢复与接口契约。Node 6 项通过，覆盖加密、文件完整性、密码与版本比较。模拟合作方只使用公开接口样例，尚未联调真实服务。Windows 专项测试使用独立的 WebView2 临时配置，模拟发布信息不会发到 GitHub。

## 0.1.0-beta.1 验收记录

使用合成数据、临时目录和 Windows Edge 的独立浏览器上下文。测试不访问真实聊天账号、主服务器或合作方。通过这些检查不代表已完成安全审计。

| 检查 | 结果 |
| --- | --- |
| Python 服务端 7 项 | 通过。来源、凭据、非法输入、成员权限、跨服隔离、文件配额边界、重复提交、过期信令与公开接口 |
| 并发和恢复 | 8 个线程向同一临时实例提交 200 条模拟数据，重新打开 SQLite，分 5 页读回全部顺序号，无遗漏或重复。非公网吞吐基准 |
| Node 加密 4 项 | 通过。伪造签名、替换公钥、错收件人、上下文或密文变更均被拒绝。8 MiB 文件加解密一致，改动后拒绝。错误密码与错误站点拒绝解锁 |
| 浏览器 | Windows Edge 无头模式通过。1340×850 和 390×844。模拟数据初始化、搜索、草稿、多账号收发、HTML 按文本显示、断线补收、256 KiB 文件逐字节回读、加密备份恢复与文件助手同步 |
| 通话 | 模拟麦克风。两人和三人前台通话，检测各端媒体元素播放时间前进，静音按钮与挂断通过。没有测主观音质 |
| 外部接口 | 模拟消费者验证正常响应、空列表、版本错误和越权拒绝。未与合作方联调 |
| 下载量 | 按实际本机 HTTP 响应体统计，核心 HTML、CSS、JS、SVG 与 manifest 合计 442263 字节，开启 gzip 后 149300 字节。排除 PNG 安装图标、模拟数据模块、HTTP 头和业务数据 |
| 进程样本 | Windows Python 3.12 同进程开本地服务、下载并校验静态文件后工作集约 36 MiB。含测试工具，不是独立服务的峰值，也不包含浏览器 |
| 部署 | 本机可运行。Docker Compose 只校验了 YAML 解析。尚未测 iOS、Android 真机、系统软键盘、应用后台、跨公网 NAT、TURN、长期压力和真实设备丢失 |

## 复现

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
node --test tests/crypto.test.mjs tests/releases.test.mjs
python mock_partner.py
python -m pip install playwright
python tests/browser.py
```

Node 测试使用 Node 24，无需 npm。浏览器测试默认调用本机 Edge，需空闲端口 18971–18973。可将 BROWSER 环境变量设为 chrome 使用已安装的 Chrome。截图位于 test-output。测试模拟麦克风，使用临时浏览器配置。测试不修改已登录浏览器。

Windows 离线依赖包可在干净源码目录中构建。需要 Python 3.12。发布包不包含 Python、Node、浏览器、测试工具或账号。构建脚本使用文件白名单，校验 ZIP 完整性并在独立临时目录禁用全局 site-packages 后验证依赖可导入。

```sh
python -m pip install --no-deps --target .runtime -r requirements.txt
python bundle.py
```

# 涟信集成接口 v1

适用对象是独立应用的服务端。仅允许读取公开的站点功能和服务入口。合作应用不需要涟信账号。双方不交换数据库、凭据、私钥、联系人、聊天或文件。关闭合作应用不会影响聊天。

| 方法与路径 | 用途和参数 | 权限 | 正常响应 |
| --- | --- | --- | --- |
| GET /integration/v1/info | 查询当前站点。无路径变量和查询参数 | 匿名只读 | version 整数 1，client 是站点首页，features 是功能名数组，privateAI 和 moderation 均为 false，maxFileBytes 为 8388608 |
| GET /integration/v1/services | 读取站点所有者配置的统一入口。无参数 | 匿名只读 | items 数组，默认空，最多一项。title 为 1–32 字符，url 是无账号、查询串和片段的 HTTPS 地址 |
| GET / | 用户主动跳转到涟信首页。无参数 | 公开页面 | 用户自行注册或解锁。不支持代登录、预填消息、后台发送 |

请求使用 HTTPS。禁止携带 Authorization、Cookie、用户标识、追踪参数和请求体。跨域页面直接读取不受支持，请从合作方后端调用，或只显示用户主动打开的普通链接。只允许预先配置并核实的主机，拒绝自动跳转。推荐连接超时 3 秒、读取超时 5 秒。

```json
{"version":1,"client":"https://chat.example.org/","features":["dm","group","assistant","file","call"],"privateAI":false,"moderation":false,"maxFileBytes":8388608}
```
```json
{"items":[{"title":"服务说明","url":"https://example.org/help"}]}
```

失败格式为 `{"error":"invalid_request"}`。400 表示参数或鉴权头不合法，403 表示来源或 Host 不匹配，404 表示路径不支持，405 表示方法错误。遇到这些错误时检查配置，不自动重试。超时、429、5xx 最多退避重试一次，失败隐藏入口。遇到未知主版本或字段类型错误应停止接入。新字段可忽略，破坏性变更使用新版本路径。

## 模拟与联调

运行 `python mock_partner.py` 仅消费内存样例。运行 `python -m unittest discover -s tests` 可核对模拟客户端与临时服务的响应、错误和权限。模拟客户端不导入涟信内部代码。

站点所有者通过 SERVICE_TITLE 和 SERVICE_URL 同时配置一个静态入口。只在用户主动打开设置时读取本站目录，只有点击后才访问目标服务。没有图片、像素、用户画像、点击回传或远程脚本。外站仍可看到普通访问的网络信息。

正式联调时先与另一项目确认目标域名和入口文案，再使用隔离的测试站点验证正常、空列表和断网降级。当前未对接另一项目。其他 /v1/* 路由仅供涟信自身使用，不是跨项目接口。

# 第三方组件

信道自有代码按 MIT 许可发布。依赖保留各自的许可。

- [OpenPGP.js 6.3.3](https://github.com/openpgpjs/openpgpjs/tree/804cf464668fa088e20f7d3fe4501e39aa4cd4e1) 使用 LGPL-3.0-or-later。分发的是 [npm 包](https://registry.npmjs.org/openpgp/-/openpgp-6.3.3.tgz) 中未修改的 dist/openpgp.min.mjs，[对应源代码](https://github.com/openpgpjs/openpgpjs/archive/804cf464668fa088e20f7d3fe4501e39aa4cd4e1.zip) 可以独立重建。许可在 web/vendor/LICENSE 与 web/vendor/GPL-3.0。替换同名模块即可加载兼容修改版。请保留文件内的第三方声明。
- [Waitress 3.0.2](https://github.com/Pylons/waitress/tree/v3.0.2) 按 ZPL 2.1 分发。源码仓库仅引用依赖，离线包包含上游 Python 源文件与 .runtime/waitress-3.0.2.dist-info/LICENSE.txt。
- Docker 示例引用独立的 Python 和 Caddy 镜像，镜像不随软件打包。浏览器测试依赖 Playwright，不随运行包提供。

- Windows 客户端静态链接 [Microsoft.Web.WebView2 SDK 1.0.4443.33](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.4443.33) 的加载器。构建时固定 SDK 的 SHA-256，微软 LICENSE.txt 和 NOTICE.txt 全文在「关于信道」中提供。运行时由系统独立维护。

## 完整性

OpenPGP.js npm 归档的 SHA-512（Base64）

```
W0foQI+Zb7/TCy7Z50gqZejYe3oJkiZJ9OSV4ImuRT8MmoKOJhtAMvRm6w9STlyYluLiuezG7+0Qdqbcmmx7ig==
```

web/vendor/openpgp.min.mjs 的 SHA-256

```
5d63085d570ae5daf5541ea1fa862f49b051444f96650a03b640671fea739da7
```

<p align="center">
  <img src="logo.png" width="88" alt="朝闻日报">
</p>
<h1 align="center">朝闻日报 · Daily Feed</h1>
<p align="center">为每个会话编一份早报，把天气、新闻、AI、数码和游戏排进一张横版图片。</p>
<p align="center">
  <a href="https://docs.astrbot.app/"><img alt="AstrBot 4.30+" src="https://img.shields.io/badge/AstrBot-4.30%2B-435ac0"></a>
  <a href="https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/actions/workflows/tests.yml"><img alt="插件测试" src="https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/actions/workflows/tests.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="AGPL-3.0" src="https://img.shields.io/badge/License-AGPL--3.0-20776c"></a>
</p>
<p align="center">
  <a href="docs/zh/usage.md">使用手册</a> ·
  <a href="docs/en/usage.md">English guide</a> ·
  <a href="docs/images/report.webp">查看完整日报</a> ·
  <a href="CHANGELOG.md">更新记录</a> ·
  <a href="https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/issues">反馈问题</a>
</p>

[![日报编辑器，左侧选择和调整栏目，右侧预览横版日报](docs/images/studio.webp)](docs/images/report.webp)

## 先收一份日报

1. 在 **AstrBot 4.30.0 或更高版本 → 插件管理** 中选择从仓库安装，复制下方地址。已安装独立旧版 AI 日报的用户，请先停用旧插件，避免命令冲突。
2. 在会话中发送 **`/日报`**，也可用 `/朝闻日报`、`/AI日报` 或 `/dai`。所有命令只回复一张 JPG。信息源无需 API Key 或 Cookie。
3. 进入 **扩展功能 → 朝闻日报**，在「日报编辑」中选择栏目。点天气旁的齿轮换城市，点「版式与样式」调主题和条数。预览满意后，点右上角 **保存设置**。

```text
https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed
```

## 给不同会话安排推送

| 想做什么 | 在哪里操作 |
| --- | --- |
| 添加接收方 | 顶部 **推送名单 → 添加会话**。AIOCQHTTP 可搜索群名或群号。其他平台可在目标会话发送 `/sid`，粘贴完整会话标识 |
| 控制推送范围 | 默认白名单，空名单不推送。黑名单只在已添加的会话中排除勾选项。两份名单独立保存，都约束手动和定时推送 |
| 现在发一次 | 保存后点右上角 **手动推送**，选择接收方并确认。无需打开定时开关 |
| 每天自动发送 | 在名单行打开 **定时推送** 胶囊开关，进入 **日报设置 → 定时推送** 选择星期和北京时间。初始关闭，每份配置最多 8 个时间点 |
| 为某个群单独选栏目 | 在该行点 **日报设置**，只改需要不同的项目。未覆盖的项目继续跟随默认设置，点「恢复默认」可取消覆盖 |

例如，工作群周一到周五 08:30 收到北京、杭州天气和要闻，游戏群每天 20:00 收到 Steam 特惠、Epic 限免和二游资讯。两群的成员随时可以用 `/日报` 查询。

<details>
<summary>查看推送名单与手动发送窗口</summary>

![会话名单、定时开关和各会话设置入口](docs/images/audience.webp)

[手动推送确认窗口](docs/images/push.webp) · [手机端定时设置](docs/images/mobile.webp)
</details>

## 13 个独立栏目

前七项默认开启。除天气外，每栏默认最多 **6 条**，可统一调到 1–20 条，也可在栏目齿轮中单独设置。长栏目会自动换列续排，封面、摘要和筛选项按栏目提供。

| 栏目 | 来源 | 可选内容 |
| --- | --- | --- |
| [本地天气](docs/images/weather.webp) | 中央气象台 | 1–6 座城市，今日预报和实时观测，可显示体感、风况、湿度、降水与日出日落 |
| 今日要闻 | 中国新闻网 | 最新发布或要闻优先 |
| AI 前沿 | [AIHOT](https://aihot.news/) | 全部动态或精选，按原始发布时间筛选 |
| 数码产品 | 快科技、超能网、爱范儿 | 手机、电脑与外设、DIY 硬件 |
| [Steam 特惠](docs/images/steam.webp) | Steam 国区商店 | 按价格、降幅筛选和排序，显示原价、到手价、立省金额和截止时间 |
| Epic 喜加一 | Epic 国区商城 | 正在限免、限免预告 |
| [二游资讯](docs/images/games.webp) | [GameHOT 二游区](https://gamehot.org/all?zone=acg)、游民星空、17173 | 默认看全频道，新作也可出现。可从 [64 款游戏](docs/images/game-scope.webp) 中指定关注对象 |
| 科技快讯 | Solidot、少数派 | 科技新闻与产品体验 |
| 开发者社区 | 掘金 | 开发文章 |
| 财经速读、体育动态 | 中国新闻网 | 两个频道分别开关 |
| B 站热门、今日番剧 | 哔哩哔哩 | 两个栏目分别开关，可设最低播放量或只看待播 |

[![点击查看横版日报原尺寸样图](docs/images/report.webp)](docs/images/report.webp)

## 平台与投递条件

以下 16 个适配器接入了图片指令和按会话推送。平台能力按 AstrBot 4.30.4 的适配器实现核对。实际到账取决于机器人权限、连接和平台规则。

| 平台 | 使用提示 |
| --- | --- |
| AIOCQHTTP | 支持群聊和好友列表，群聊显示为「群名称(群号)」 |
| QQ 官方、QQ 官方 Webhook | 使用 OpenID 或完整 `/sid`。重启后先在目标群与机器人互动，群推送需有可用上下文和权限 |
| Telegram、飞书、钉钉、Discord、Slack、KOOK、Mattermost、Satori、AstrBot WebChat | 选择对应实例，原样粘贴 `/sid` 的结果。Telegram 话题编号和负号需要保留 |
| 企业微信应用、微信个人号 | 企业微信仅应用模式可按会话推送。个人号需有可发送的会话 |
| LINE | 配置 AstrBot 文件服务，保证 LINE 可通过 HTTPS 访问图片 |
| Misskey | 开启文件上传。主动推送仅限私聊和聊天室，防止误发公开动态 |

微信公众号、企业微信智能机器人和企业微信客服模式仅保留指令查询。**已提交** 表示已交给适配器，不能用作到账回执。没有收到推送时，请依次检查名单、定时开关、星期与时区、机器人实例和平台权限。

## 字体与高级配置

- **字体**　默认内置一份[霞鹜 975 圆体](https://github.com/lxgw/975Yuan)，无需下载字体。在 **日报编辑 → 版式与样式 → 日报字体** 搜索系统字体，或点「上传字体」导入自己的 TTF、OTF 或 TTC。可按会话单独选择。缺字会依次尝试内置字体和系统字体。[字体推荐与安装](docs/zh/usage.md#自定义日报字体)
- **图片与缓存**　发送的 JPG 最大 1.5 MiB。预览共用内存缓存，最长 5 分钟。插件不保存已发送的日报，平台适配器可能另行生成临时文件。网站请求默认超时 30 秒，来源缓存默认 1 小时。[配置、备份与迁移](docs/zh/usage.md#高级配置和旧版迁移)
- **数据与隐私**　插件访问固定的公开接口、RSS 和网页获取内容。天气会查询所选地区的站点，浏览器从 QQ 头像服务加载群头像时会带上群号。会话标识和投递记录保存在插件数据目录，请勿公开配置文件。网站可能限流或变更，价格与领取资格以商店为准。

<details>
<summary>本地开发与测试</summary>

使用 Python 3.12+。在插件仓库根目录运行以下命令。测试使用离线样本，不连接真实聊天账号。

```sh
python -m pip install -r requirements.txt pytest ruff
python -m pytest tests -q
ruff format --check .
ruff check .
```

所有运行模块通过 `from astrbot.api import logger` 记录日志。CI 通过 Ruff 检查日志导入和阻塞式 HTTP 客户端。

入口 `main.py` 对接 AstrBot 生命周期。配置与调度位于 `daily_feed/profiles.py` 和 `daily_feed/delivery.py`，数据源与排版分别位于 `daily_feed/providers/` 和 `daily_feed/rendering/`。编辑器位于 `views/studio/`，通过 AstrBot Bridge 调用插件接口，无需独立服务。

</details>

由 **清蒸云鸭** 维护 · [AGPL-3.0](LICENSE) · [字体来源与 OFL 授权](assets/README.md) · [AstrBot 开发文档](https://docs.astrbot.app/dev/star/plugin-new.html)

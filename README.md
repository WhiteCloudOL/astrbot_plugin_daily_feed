<p align="center"><img src="logo.png" width="84" alt="朝闻日报"></p>

# 朝闻日报 · Daily Feed

在 AstrBot 里发送 `/日报`，把所选栏目排成一张 JPG。工作群可以只看天气、新闻和 AI，游戏群可以另选折扣、限免、二游资讯和番剧。支持按平台与会话设置不同的推送时间。

[中文使用说明](docs/zh/usage.md) · [English guide](docs/en/usage.md) · [完整日报样图](docs/images/report.jpg) · [多城市天气样图](docs/images/weather.jpg)

![朝闻日报编辑页面](docs/images/studio.png)

## 安装与使用

1. 在 AstrBot **4.30.0 及以上版本**的插件管理中通过仓库地址安装 `https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed`。如已安装旧版 AI 日报，请先停用旧版以免命令冲突。
2. 打开 **扩展功能 → 朝闻日报**，选择默认栏目、天气城市和版式，点击 **保存设置**。也可从插件详情打开此视图。
3. 在群聊或私聊发送 `/日报`。别名为 `/朝闻日报`、`/AI日报` 和 `/dai`。所有命令均只返回一张日报图片。
4. 打开顶部的独立页面 **推送名单**，添加会话后勾选并保存。每行的胶囊开关控制定时推送。点 **日报设置 → 定时推送** 选择星期和时间，或用右上角的 **手动推送** 立即发送。默认使用白名单，自动发送初始关闭。

![推送名单与手动推送入口](docs/images/audience.png)

## 13 个独立栏目

前 7 个默认开启。点每个栏目右边的齿轮进入独立设置。天气可跨省选择最多 6 个城市，其他栏目可通过滑块设置每栏 1 至 20 条，默认 6 条。可在「版式与样式」统一调整，也可单独设置条数、摘要和关键词。长栏目会自动续栏。数码、游戏、视频和番剧支持封面开关。

| 栏目 | 来源 | 可选内容 |
| --- | --- | --- |
| 本地天气 | 中央气象台 | 今日预报与实时气温、体感、湿度、风况、风速、降水、气压、日出日落 |
| 今日要闻 | 中国新闻网 | 最新发布或要闻优先 |
| AI 前沿 | AIHOT | 最新动态或只看精选，按原始发布时间筛选 |
| 数码产品 | 快科技、超能网、爱范儿 | 手机、电脑与外设、DIY 硬件 |
| [Steam 特惠](docs/images/steam.jpg) | Steam 国区商店 | 封面、折扣、现价、原价、立省金额和截止时间，可按价格或降幅筛选与排序 |
| Epic 喜加一 | Epic 国区商城 | 正在限免、限免预告 |
| [二游资讯](docs/images/games.jpg) | [GameHOT 二游区](https://gamehot.org/all?zone=acg)、游民星空、17173 | 默认覆盖整个二游区，亦可从 [64 款游戏](docs/images/game-scope.png) 中指定关注对象，近 1 至 14 天 |
| 科技快讯 | Solidot、少数派 | 科技新闻和产品体验 |
| 开发者社区 | 掘金 | 开发文章 |
| 财经速读、体育动态 | 中国新闻网 | 当日各频道新闻，独立开关 |
| B 站热门、今日番剧 | 哔哩哔哩 | 最低播放量、仅待播，独立开关 |

日报内置[霞鹜 975 圆体](https://github.com/lxgw/975Yuan)，标题使用粗体，摘要与来源使用常规字重。Linux、Windows 和 macOS 上均可离线渲染中文、英文和数字，无需另装字体。WebUI 使用本地字体子集。

![横版多栏日报](docs/images/report.jpg)

预览与发送共用 JPG 排版，每张最多 1.5 MiB，通常长边不超过 2560 像素，六列及以上最多 3072 像素。相同预览在内存中最多复用 5 分钟。发送的图片无需保存到磁盘。

所有来源使用公开接口、网页或 RSS，无需填写 API Key、Cookie 或源地址。部分接口由网站前端使用，可能限流、变更或受地区网络影响。社区热门按平台排行展示。商店价格和领取资格以账号所在区的商店结算页为准。

## 开发

- `main.py` 对接 AstrBot 生命周期和聊天命令。
- `daily_feed/profiles.py` 管理默认配置、会话覆盖和时间校验，`daily_feed/delivery.py` 负责按会话记录投递。
- `daily_feed/providers/` 负责网络与来源解析，`service.py` 合并、排序和去重。
- `daily_feed/rendering/` 负责单图排版，字体随插件分发。预览、查询、手动和定时推送共用 `ReportBuilder`。
- `views/studio/` 是原生插件页面，通过 AstrBot Bridge 调用 `daily_feed/web.py`，无独立服务和前端构建步骤。

使用 Python 3.12+，安装 `requirements.txt` 及 pytest、Ruff 后在插件目录运行 `python -m pytest tests -q`、`ruff format --check .` 和 `ruff check .`。测试使用离线样本。

作者 **清蒸云鸭** · [AGPL-3.0](LICENSE) · [字体说明与授权](assets/README.md)

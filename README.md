<p align="center"><img src="logo.png" width="84" alt="朝闻日报"></p>

# 朝闻日报 · Daily Feed

在 AstrBot 里发送 `/日报`，把所选栏目排成一张 PNG。工作群可以只看天气、新闻和 AI，游戏群可以另选折扣、限免、二游公告和番剧。支持按平台与会话设置不同的推送时间。

[中文使用说明](docs/zh/usage.md) · [English guide](docs/en/usage.md) · [完整日报样图](docs/images/report.png)

![朝闻日报编辑页面](docs/images/studio.png)

## 安装与使用

1. 在 AstrBot **4.30.0 及以上版本**的插件管理中通过仓库地址安装 `https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed`。如已安装旧版 AI 日报，请先停用旧版以免命令冲突。
2. 打开 **扩展功能 → 朝闻日报**，选择默认栏目、天气地区和版式，点击 **保存设置**。也可从插件详情打开此视图。
3. 在群聊或私聊发送 `/日报`。别名为 `/朝闻日报`、`/AI日报` 和 `/dai`。所有命令均只返回一张日报图片。
4. 要定时发送，在目标会话发送 `/sid`，将完整 UMO 填入 **添加会话**，然后到 **定时推送** 选择时间、星期并打开自动发送。默认关闭主动推送。

## 11 个独立栏目

| 栏目 | 固定来源 | 收录规则 |
| --- | --- | --- |
| 本地天气 | 中央气象台 | 按省份和气象站选择，展示当日预报和有效实况 |
| 今日要闻 | 中国新闻网 | 北京时间当日要闻优先，滚动新闻补充 |
| AI 前沿 | 量子位、IT之家 | 近 72 小时，综合专栏与主题筛选，按发布时间排序 |
| 科技快讯 | IT之家 | 近 72 小时，启用 AI 栏目时分流 AI 新闻 |
| Steam 特惠 | Steam 中国区商店 | 当前人民币折扣、现价和可用的截止时间 |
| Epic 喜加一 | Epic 游戏商城中国区 | 核对限免时间和实际价格，预告单独标注 |
| 二游公告 | 米游社公告 | 近 14 天，支持原神、崩坏：星穹铁道、绝区零、崩坏3 |
| 财经速读、体育动态 | 中国新闻网 | 当日各频道新闻，可分别开关 |
| B 站热门、今日番剧 | 哔哩哔哩 | 社区热门视频与当日番剧时间表，可分别开关 |

所有来源使用公开接口或 RSS，无需填写 API Key、Cookie 或源地址。部分接口由网站前端使用，可能限流、变更或受地区网络影响。社区热门按平台排行展示。商店价格和领取资格以账号所在区的商店结算页为准。

## 开发

- `main.py` 对接 AstrBot 生命周期和聊天命令。
- `daily_feed/profiles.py` 管理默认配置、会话覆盖和时间校验，`daily_feed/delivery.py` 负责按会话记录投递。
- `daily_feed/providers/` 负责网络与来源解析，`service.py` 合并、排序和去重。
- `daily_feed/rendering/` 负责单图排版，字体随插件分发。预览、查询和定时推送共用 `ReportBuilder`。
- `views/studio/` 是原生插件页面，通过 AstrBot Bridge 调用 `daily_feed/web.py`，无独立服务和前端构建步骤。

使用 Python 3.12+，安装 `requirements.txt` 及 pytest、Ruff 后在插件目录运行 `python -m pytest tests -q`、`ruff format --check .` 和 `ruff check .`。测试使用离线样本。

作者 **清蒸云鸭** · [AGPL-3.0](LICENSE) · [字体说明与授权](assets/README.md)

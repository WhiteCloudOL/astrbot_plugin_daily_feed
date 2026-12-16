# 朝闻日报更新记录

历史版本按仓库中的 `metadata.yaml` 和 Git 提交日期整理。点击版本号可查看对应代码。

## 2.6.1 · 2026-12-16

- **日志与检查**　插件入口和各子模块统一使用 AstrBot 的 `logger`。CI 增加 Ruff 检查，阻止引入独立日志模块或同步 HTTP 客户端 `requests`。
- **网络与上传**　资讯请求只允许同源 HTTPS 跳转，封面仍禁止跳转。限制连接数、响应大小和等待时间。字体上传完成或失败后关闭上传流，安装成功后清理预览缓存。
- **异步与并发**　将耗时的资讯解析、配置和投递记录写入移到工作线程。同一版本的并发保存只接受一次。取消渲染时等待工作线程退出再释放名额。
- **推送**　防止重复启动调度器、轮询重叠以及对同一目标同时发送。投递记录写入失败时暂停后续定时发送，恢复写入后再继续。修复 QQ、飞书和 Slack 开启会话隔离后可能无法匹配群配置的问题。

## 2.6.0 · 2026-12-16

- **平台**　推送名单增加 Telegram、飞书、钉钉、Discord、Slack、KOOK、企业微信应用、微信个人号、Satori、LINE、Mattermost、Misskey 和 WebChat。补全适配器声明和各平台发送条件。新增实例匹配检查，保留话题与频道标识。
- **字体**　内置一份 XZ 无损压缩的霞鹜 975 圆体常规体。在「版式与样式」按名称搜索系统字体或上传自选字体，可单独设置每个会话的字体。缺字时逐字回退到内置和系统字体。标题由渲染器加粗。
- **投递保护**　生成期间保存新配置会取消旧批次的剩余发送。配置读失败时保留原文件并停用推送，投递记录损坏时暂停定时任务。避免向固定 Webhook 或 Misskey 公开动态误投。
- **安装与文档**　压缩包加入大小检查。文档配图转为 WebP，保留 PNG 标志。重写首页，补齐中英文指南和更新记录。

## [2.5.0](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/commit/7a91d17) · 2026-12-15

- 二游资讯默认读取 GameHOT 二游区全频道，可选择关注 64 款游戏。原三款默认名单迁移为全部二游，已自定义的会话名单保留。
- 请求超时默认 30 秒，范围 5–120 秒。信息源缓存默认 3600 秒，范围 60–21600 秒。
- 同日[后续修复](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/commit/842c128)限制临近午夜时的预览有效期，未单独升版。

## [2.4.1](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/commit/4f553d6) · 2026-12-15

- Steam 特惠改用价格卡片，突出折扣和现价，展示封面、划线原价、立省金额与截止时间。

## [2.4.0](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/commit/9094178) · 2026-12-15

- 天气卡片组合今日预报和实时观测。二游栏目从公告改为媒体资讯。
- 增加独立推送名单、会话定时开关与预览缓存。长栏目支持换列续排。
- 单图输出改为压缩 JPG，限制长边和文件体积。

## [2.3.0](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/commit/e8a8abd) · 2026-12-15

- 内置跨平台中英文圆体和浏览器字体子集。每栏默认上限从 4 条调整为 6 条。

## [2.2.1](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/commit/7057b77) · 2026-12-15

- 报头改为日出和月夜几何图案，分别适配明暗主题。

## [2.2.0](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/commit/90a7ef8) · 2026-12-15

- 增加全局及单栏条数滑块，支持 1–20 条。更新图文布局和装饰。

## [2.1.0](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/commit/a205eef) · 2026-12-15

- 扩展至 13 个栏目，加入数码产品、多城市天气、横版多栏布局、独立栏目设置与封面。
- 接入 AIOCQHTTP 和 QQ 官方会话选择，增加黑白名单及手动发送。

## [2.0.0](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed/commit/ff593eb) · 2026-12-15

- 本仓库首个版本。从 AI 日报扩展为 11 栏目的综合日报，提供单图 PNG 查询、WebUI 编辑、默认配置继承和按平台会话定时投递。

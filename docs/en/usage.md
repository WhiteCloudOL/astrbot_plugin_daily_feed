# Daily Feed for AstrBot

Install the [plugin repository](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed) on AstrBot 4.30 or newer. Open **Extensions → 朝闻日报** or open the view from the plugin details. The editor uses Chinese labels. No API keys or cookies are required.

The JPG renderer uses one bundled LXGW 975 Yuan SC Regular font and adds a stroke to headings for Chinese and English on Linux, Windows and macOS. No system font installation or font download is required. The editor uses local web subsets and falls back to browser fonts for uncommon characters in dynamic content.

Use **日报编辑** to edit an edition. The separate **推送名单** page manages all recipients.

## Custom report font

Choose a default or session profile and open **日报编辑 → 版式与样式 → 日报字体**. Search by font name or filename. System fonts come from the AstrBot host or container. Reload the plugin to discover newly installed system fonts.

Click **上传字体** to upload a trusted TTF, OTF or TTC file up to 32 MiB. Collections use the first face. A matching file is reused. Rename a different file with the same name before uploading. Uploaded fonts are installed immediately in `data/plugin_data/astrbot_plugin_daily_feed/fonts/` for all profiles, even if you discard the draft. You can also copy fonts to this directory and refresh the editor.

Review the preview and click **保存设置** to apply the selection to commands and delivery. Use **恢复默认** to inherit the default font again. The editor interface uses its own local web subset.

[Font search and upload](../images/font-picker.webp)

Try [Source Han Sans SC](https://github.com/adobe-fonts/source-han-sans/releases), [Noto Sans CJK SC](https://github.com/notofonts/noto-cjk/releases) or [LXGW WenKai](https://github.com/lxgw/LxgwWenKai/releases). Check each font license before use. Missing glyphs fall back to the bundled font, then common system fonts on Windows, macOS or Linux. The plugin unpacks and verifies one cached TTF under `cache/` on first use. Keep custom fonts in `fonts/`.

## Choose a profile

**默认设置** controls every field that a session inherits. Use `/sid` in the destination chat and paste the full platform-qualified ID into **添加会话**. A group on a different platform can have the same numeric ID and a different profile. Labels stay in the editor.

**跟随默认** marks inherited fields. Select **恢复默认** to remove a field override. The ordered module list is one field. The recurring schedules are another. **保存设置** saves all draft changes across profiles. Unsaved previews never send messages.

## Edit the report

Use **信息栏目** to toggle and reorder 13 sections. The seven enabled by default cover weather, headlines, AIHOT, phones and PC hardware, Steam, Epic and anime game news. The other six cover technology, developers, finance, sports, popular Bilibili videos and anime. Send `/日报` or `/dai` to receive one landscape JPG.

![Section switches and preview](../images/studio.webp)

Under **信息栏目**, use the gear beside **本地天气** to manage cities and the gear beside **二游资讯** to choose games. Choose a province and city, then click **添加城市**. Repeat across provinces for up to six cities. Use **上移** to move a city up and **移除** to remove it. Click **应用设置** to preview, then **保存设置** to persist. Weather starts in Beijing. The general article limit does not truncate the city list. Each card shows the daily outlook and temperature range, plus a timestamped observation. Toggle symbols, forecast wind, sunrise and sunset. Under **显示实况**, select apparent temperature, humidity, wind, wind speed, precipitation and pressure. Missing fields and observations from a different day, the future or at least three hours ago are hidden.

[Example forecast for three cities](../images/weather.webp)

![Multiple cities](../images/weather-dialog.webp)

Under **二游资讯**, **全部二游** reads the [GameHOT ACG channel](https://gamehot.org/all?zone=acg) directly. It includes new titles outside the picker, skips official notices and falls back to the site's anime-game tag. Time, keyword and item limits still apply. **指定游戏** enables an optional filter with 64 titles in four groups. Search by name or alias and use **只看已选** to check the selection. The filter also consults GamerSky and 17173 sections where available. Covers depend on these sections. Some games have no recent coverage.

The legacy global list of 原神, 崩坏：星穹铁道 and 绝区零 in that exact order migrates to the whole channel. Other lists and explicit session overrides are preserved. You can select those three titles again after upgrading.

[Game picker](../images/game-scope.webp) · [Full channel sample](../images/games.webp)

The other gears control entry counts, summaries, source labels, time, pricing, video statistics, keywords and source-specific filters. Separate keywords with spaces or commas. Any included term matches and exclusions take priority. Select AIHOT highlights, product categories, price and discount limits, upcoming giveaways or a minimum video view count. Hardware, game and video sections can show thumbnails. **版式与样式** offers **晴空日出** (light) and **暮色深蓝** (night). Under **每栏最多展示**, drag the slider or use the arrow keys to set a shared cap of 1–20 items per section. New installations default to six items. Updates keep saved limits. Use a section’s own slider to override this cap. Click **跟随统一设置** to use the shared value again.

Filtering can leave fewer items. Long sections flow into adjacent columns marked **续**. Long titles and summaries still use an ellipsis. Columns align at the bottom except for the last one. JPG output stays within 1.5 MiB and scales down to a maximum long edge of 2560 pixels or 3072 for six or more columns. Dense editions have smaller text. Click **放大** to inspect the image.

Identical concurrent previews share one render. Previews expire after at most five minutes, limited by the source cache lifetime and midnight in China. The browser stores up to three previews and the plugin stores up to five in memory within 12 MiB. Delivery images are created separately and released after use without writing files.

Steam cards highlight the discount and sale price, with the original price struck through. Savings and the deadline in UTC+8 appear below when available. The section gear controls covers, original price and savings, and sale price and deadline. Text expands to the full card width when artwork is missing.

[Steam offers](../images/steam.webp) · [Steam filters](../images/steam-settings.webp) · [Shared limit](../images/layout.webp)

## Manage recipients and send now

Open **推送名单** next to **日报编辑**. Search by chat, platform or ID. Select all applies only to the filtered list. Click **添加会话** and select a bot and chat type. AIOCQHTTP supports searching groups by name or number. The browser requests group icons from QQ and falls back to initials. QQ Official accepts OpenIDs or a full `/sid` result. After a restart, interact with the bot in the group first so the adapter can recover the chat context.

**白名单** allows only checked destinations by default. **黑名单** excludes checked destinations from the registered sessions. The two lists are saved separately. They apply to both scheduled and manual delivery. Chat commands remain available. The **定时推送** switch in each row controls that chat’s schedule independently of manual delivery. Excluded chats retain their schedule settings. Click **日报设置** beside a chat to customize its edition. Save to apply changes.

For Telegram, Feishu, DingTalk, Discord, Slack, KOOK, Mattermost, Satori and WebChat, select the bot and paste the entire `/sid` result from the destination. Preserve the instance ID, case, minus signs, colons and topic suffixes such as `demo:GroupMessage:-10025#321`. Use enterprise application mode for WeCom and an active conversation for personal WeChat. LINE requires a publicly reachable HTTPS file service. Misskey requires file uploads and only supports proactive delivery to `chat%` and `room%` destinations. WeChat Official Accounts, WeCom AI bots and WeCom customer service only support command replies here.

![Delivery lists](../images/audience.webp)

Save first, then click **手动推送** in the page header. Choose recipients and confirm. Each receives its own saved edition even when scheduling is disabled. Submission to the adapter does not guarantee receipt.

[Confirm recipients](../images/push.webp)

## Schedule delivery

Under **定时推送**, toggle **自动发送** and choose weekdays and times in UTC+8. Delivery starts disabled. Only explicitly added sessions receive proactive messages. Each profile can contain up to eight schedules. Duplicate times are merged. Failed destinations retry for up to 15 minutes on the same day. Your platform must permit proactive image messages.

<img src="../images/mobile.webp" width="330" alt="Schedule editor">

**编辑会话 → 移除会话** removes the session after saving. Its manual queries then use the default profile. AstrBot plugin settings control request timeout (5–120 seconds, default 30), source cache lifetime (60–21600 seconds, default 3600) and scheduler polling. Updates preserve saved values. Back up the private settings in `data/plugin_data/astrbot_plugin_daily_feed/`.

When a delivery record cannot be saved, the scheduler retains it in memory and pauses subsequent scheduled deliveries until it can save again. Check disk space and permissions before restarting, as a restart can lose unsaved records.

If `settings.json` is unreadable, the plugin keeps the file intact, disables delivery and answers commands with defaults. An unreadable `delivery_state.json` pauses scheduled delivery to avoid duplicates. Restore the affected file and reload. Saving a new configuration cancels the remaining stale deliveries before the next scheduler check.

Version 2.0 destinations migrate to the allowlist with their schedule switches unchanged. The original six default sections gain the hardware section. Reload the plugin and refresh the page after updating.

When upgrading from AI Daily, disable the original plugin, enable Daily Feed in the relevant AstrBot profiles, and re-enter the destinations and schedules. The repository installer does not import old settings. The former AIHOT commands with arguments and Markdown options have been removed.

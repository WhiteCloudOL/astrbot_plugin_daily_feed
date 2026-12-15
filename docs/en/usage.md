# Daily Feed for AstrBot

Install the [plugin repository](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed) on AstrBot 4.30 or newer. Open **Extensions → 朝闻日报** or open the view from the plugin details. The editor uses Chinese labels. No API keys or cookies are required.

The PNG renderer uses bundled regular and bold LXGW 975 Yuan SC fonts for Chinese and English on Linux, Windows and macOS. No system font installation or font download is required. The editor uses local web subsets and falls back to browser fonts for uncommon characters in dynamic content.

## Choose a profile

**默认设置** controls every field that a session inherits. Use `/sid` in the destination chat and paste the full platform-qualified ID into **添加会话**. A group on a different platform can have the same numeric ID and a different profile. Labels stay in the editor.

**跟随默认** marks inherited fields. Select **恢复默认** to remove a field override. The ordered module list is one field. The recurring schedules are another. **保存设置** saves all draft changes across profiles. Unsaved previews never send messages.

## Edit the report

Use **信息栏目** to toggle and reorder 13 sections. The seven enabled by default cover weather, headlines, AIHOT, phones and PC hardware, Steam, Epic and game announcements. The other six cover technology, developers, finance, sports, popular Bilibili videos and anime. Send `/日报` or `/dai` to receive one landscape PNG.

![Section switches and preview](../images/studio.png)

Select the gear on **本地天气** or open **地区与版式 → 管理城市**. Choose a province and city, then click **添加城市**. Repeat across provinces for up to six cities. Use **上移** to move a city up and **移除** to remove it. Click **应用设置** to preview, then **保存设置** to persist. Weather starts in Beijing. The general article limit does not truncate the city list.

![Multiple cities](../images/weather-dialog.png)

The other gears control entry counts, summaries, keywords and source-specific filters. Separate keywords with spaces or commas. Any included term matches and exclusions take priority. Select AIHOT highlights, product categories, price and discount limits, upcoming giveaways or a minimum video view count. Hardware, game and video sections can show thumbnails. **地区与版式** offers **晴空日出** (light) and **暮色深蓝** (night). Under **每栏最多展示**, drag the slider or use the arrow keys to set a shared cap of 1–20 items per section. New installations default to six items. Updates keep saved limits. Use a section’s own slider to override this cap. Click **跟随统一设置** to use the shared value again.

Filtering can leave fewer items. Long sections flow into adjacent columns marked **续**. Long titles and summaries still use an ellipsis. Large editions scale down to keep a single landscape PNG. Click **放大** to inspect the image.

[Steam filters](../images/steam-settings.png) · [Shared limit](../images/layout.png)

## Manage recipients and send now

Open **推送名单** next to **定时推送**. Click **添加会话** and select a bot and chat type. AIOCQHTTP supports searching groups by name or number. The browser requests group icons from QQ and falls back to initials. QQ Official accepts OpenIDs or a full `/sid` result. After a restart, interact with the bot in the group first so the adapter can recover the chat context.

**白名单** allows only checked destinations by default. **黑名单** excludes checked destinations from the registered sessions. The two lists are saved separately. They apply to both scheduled and manual delivery. Chat commands remain available. Click **设置** beside a chat to customize its edition.

![Delivery lists](../images/audience.png)

Save first, then click **手动推送** in the preview header or below the list. Choose recipients and confirm. Each receives its own saved edition even when scheduling is disabled. Submission to the adapter does not guarantee receipt.

[Confirm recipients](../images/push.png)

## Schedule delivery

Under **定时推送**, toggle **自动发送** and choose weekdays and times in UTC+8. Delivery starts disabled. Only explicitly added sessions receive proactive messages. Each profile can contain up to eight schedules. Duplicate times are merged. Failed destinations retry for up to 15 minutes on the same day. Your platform must permit proactive image messages.

<img src="../images/mobile.png" width="330" alt="Schedule editor">

**编辑 → 移除会话** removes the session after saving. Its manual queries then use the default profile. Network timeout, cache lifetime and scheduler polling interval are in AstrBot's plugin configuration. Back up the private settings in `data/plugin_data/astrbot_plugin_daily_feed/`.

Version 2.0 destinations migrate to the allowlist with their schedule switches unchanged. The original six default sections gain the hardware section. Reload the plugin and refresh the page after updating.

When upgrading from AI Daily, disable the original plugin, enable Daily Feed in the relevant AstrBot profiles, and re-enter the destinations and schedules. The repository installer does not import old settings. The former AIHOT commands with arguments and Markdown options have been removed.

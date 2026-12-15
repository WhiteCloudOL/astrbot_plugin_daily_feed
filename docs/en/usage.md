# Daily Feed for AstrBot

Install the [plugin repository](https://github.com/WhiteCloudOL/astrbot_plugin_daily_feed) on AstrBot 4.30 or newer. Open **Extensions → 朝闻日报** or open the view from the plugin details. The editor uses Chinese labels. No API keys or cookies are required.

## Choose a profile

**默认设置** controls every field that a session inherits. Use `/sid` in the destination chat and paste the full platform-qualified ID into **添加会话**. A group on a different platform can have the same numeric ID and a different profile. Labels stay in the editor.

**跟随默认** marks inherited fields. Select **恢复默认** to remove a field override. The ordered module list is one field. The recurring schedules are another. **保存设置** saves all draft changes across profiles. Unsaved previews never send messages.

## Edit the report

**信息栏目** enables and reorders sections. Keep at least one. The 11 options cover weather, headlines, AI, technology, Steam deals, Epic giveaways, game announcements, finance, sports, Bilibili rankings and anime schedules. Each request returns one PNG. Send `/日报` or `/dai` in any enabled chat to see its edition.

![Section switches and preview](../images/studio.png)

**地区与版式** selects the Chinese province and weather station, light or dark design, up to six entries per section and individual games. Weather starts in Beijing. Enable the weather section before changing its station.

![Weather and layout](../images/layout.png)

## Schedule delivery

Under **定时推送**, toggle **自动发送** and choose weekdays and times in UTC+8. Delivery starts disabled. Only explicitly added sessions receive proactive messages. Each profile can contain up to eight schedules. Duplicate times are merged. Failed destinations retry for up to 15 minutes on the same day. Your platform must permit proactive image messages.

<img src="../images/mobile.png" width="330" alt="Schedule editor">

**编辑 → 移除会话** removes the session after saving. Its manual queries then use the default profile. Network timeout, cache lifetime and scheduler polling interval are in AstrBot's plugin configuration. Back up the private settings in `data/plugin_data/astrbot_plugin_daily_feed/`.

When upgrading from AI Daily, disable the original plugin, enable Daily Feed in the relevant AstrBot profiles, and re-enter the destinations and schedules. The repository installer does not import old settings. The former AIHOT commands with arguments and Markdown options have been removed.

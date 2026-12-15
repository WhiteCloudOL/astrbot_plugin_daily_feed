import { esc, avatar, chip, check } from "./components.js";

const $ = (s) => document.querySelector(s);
const bridge = window.AstrBotPluginView;
const names = new Map();
export function allowed(settings, item) {
  return settings.delivery_mode === "whitelist"
    ? item.allowlisted
    : !item.blocklisted;
}
export function display(item, platforms) {
  const [bot, kind, id] = item.target.split(":");
  if (platforms[bot] === "AIOCQHTTP" && kind === "GroupMessage") {
    const group = id.split("_").at(-1);
    const name =
      names.get(bot + ":GroupMessage:" + group) || item.label || "群聊";
    return [`${name}(${group})`, group];
  }
  return [item.label || item.target, null];
}
function recipient(s, platforms) {
  const [name, id] = display(s, platforms);
  const [bot] = s.target.split(":");
  return `${avatar(name, id)}<div class="body"><strong>${esc(name)}</strong><p>${esc(id ? bot : s.label ? s.target : platforms[bot] || bot)}</p></div>`;
}

export function audiencePanel(settings, platforms) {
  const white = settings.delivery_mode === "whitelist";
  const members = settings.sessions.filter((s) => allowed(settings, s));
  const enabled = members.filter(
    (s) => s.overrides.enabled ?? settings.defaults.enabled,
  );
  return `<div class="group"><div class="row"><h3>推送名单 · 全局</h3><button class="link" data-add>＋ 添加会话</button></div>
 <div class="chips">${chip('data-mode="whitelist"', "白名单", white)}${chip('data-mode="blacklist"', "黑名单", !white)}</div>
 <p>${white ? "仅勾选的会话允许推送。空名单不会推送。" : "勾选的会话禁止推送，其余已添加会话允许推送。"}两份名单独立保存，仅影响主动推送。</p></div>
 <div class="row list-summary"><strong>允许 ${members.length} 个 · 定时开启 ${enabled.length} 个</strong><button class="link" data-batch="${settings.sessions.some((s) => !s[white ? "allowlisted" : "blocklisted"]) ? "all" : "none"}">${settings.sessions.some((s) => !s[white ? "allowlisted" : "blocklisted"]) ? "全选" : "清空"}</button></div>
 ${
   settings.sessions
     .map((s, i) => {
       const ok = allowed(settings, s);
       return `<div class="feed destination">${check(`data-member="${i}" aria-label="${esc(display(s, platforms)[0])}"`, "", white ? ok : !ok)}${recipient(s, platforms)}
 <span class="badge ${ok ? "active" : ""}">${!ok ? "已排除" : (s.overrides.enabled ?? settings.defaults.enabled) ? "定时开启" : "仅手动"}</span><button class="link" data-configure="${i}">设置</button></div>`;
     })
     .join("") || "<p>请添加会话，可从群列表选择或粘贴 /sid。</p>"
 }
 <button type="button" class="primary wide" data-dispatch>手动推送</button>`;
}

async function contacts(bot, kind) {
  const { entries } = await bridge.apiGet("contacts", { platform: bot, kind });
  return Object.entries(entries).map(([id, name]) => {
    const target =
      bot +
      ":" +
      (kind === "group" ? "GroupMessage" : "FriendMessage") +
      ":" +
      id;
    names.set(target, name);
    return [target, `${name}(${id})`, kind === "group" ? id : null];
  });
}

export async function loadGroupNames(settings, platforms, refresh) {
  const bots = new Set(
    settings.sessions
      .filter((s) => s.target.includes(":GroupMessage:"))
      .map((s) => s.target.split(":")[0])
      .filter((id) => platforms[id] === "AIOCQHTTP"),
  );
  if (!bots.size) return;
  await Promise.allSettled([...bots].map((id) => contacts(id, "group")));
  refresh();
}

export function directory(settings, platforms, item) {
  const root = $("#directory");
  const white = settings.delivery_mode === "whitelist";
  const key = white ? "allowlisted" : "blocklisted";
  const initial = item ? item[key] : white;
  const membership = $("#membership");
  const paint = (v) =>
    (membership.innerHTML = check(
      'id="join"',
      white ? "加入白名单，允许推送" : "加入黑名单，禁止推送",
      v,
    ));
  paint(initial);
  membership.onclick = () =>
    paint($("#join").getAttribute("aria-checked") !== "true");
  root.innerHTML = `<div class="row"><feed-picker id="bot" aria-label="机器人"></feed-picker><feed-picker id="kind" aria-label="会话类型"></feed-picker></div><div id="address"></div>`;
  const bots = Object.entries(platforms).map(([id, name]) => [
    id,
    name + " · " + id,
  ]);
  const bot = $("#bot"),
    kind = $("#kind");
  bot.set(
    [["", "粘贴完整 UMO"], ...bots],
    item ? item.target.split(":")[0] : bots[0]?.[0] || "",
  );
  kind.set(
    [
      ["group", "群聊"],
      ["friend", "私聊"],
    ],
    item?.target.includes(":FriendMessage:") ? "friend" : "group",
  );
  const address = $("#address");
  async function load(clear) {
    const id = bot.value;
    const type = kind.value;
    const prefix =
      id + ":" + (type === "group" ? "GroupMessage" : "FriendMessage") + ":";
    if (clear) {
      $("#target").value = "";
      $("#label").value = "";
    }
    kind.hidden = !platforms[id];
    address.innerHTML = "";
    if (!platforms[id]) return;
    const selected = $("#target").value;
    if (platforms[id] !== "AIOCQHTTP") {
      address.innerHTML =
        '<input id="openid" placeholder="填写 QQ 官方 OpenID，或在下方粘贴 /sid" aria-label="OpenID"><p>QQ 官方群聊请先在群内与机器人互动。</p>';
      const input = $("#openid");
      if (selected.startsWith(prefix))
        input.value = selected.slice(prefix.length);
      input.oninput = () =>
        ($("#target").value = input.value.trim()
          ? prefix + input.value.trim()
          : "");
      return;
    }
    address.innerHTML =
      '<feed-picker search id="contact" aria-label="搜索会话"></feed-picker><button type="button" class="link" id="reload">刷新列表</button>';
    const picker = $("#contact");
    $("#reload").onclick = () => load(false);
    picker.set([], "", "正在读取列表…");
    picker.onchange = () => {
      $("#target").value = picker.value;
      $("#label").value = names.get(picker.value).slice(0, 40);
    };
    try {
      const entries = await contacts(id, type);
      picker.set(
        entries,
        selected,
        entries.length ? "搜索名称或编号" : "暂无可选会话，请填写 /sid",
      );
    } catch {
      picker.set([], "", "读取失败，请手动填写 /sid");
    }
  }
  bot.onchange = kind.onchange = () => load(true);
  load(false);
}

export function openDispatch(settings, platforms, revision, active, dirty) {
  const modal = $("#dispatch");
  const items = settings.sessions.filter((s) => allowed(settings, s));
  const chosen = new Set();
  if (items.includes(active)) chosen.add(active);
  const results = new Map();
  const paint = () => {
    modal.innerHTML = `<div class="row"><h2>手动推送</h2><button class="link" data-exit>关闭</button></div>
   <p>${dirty ? "请先保存设置，再推送已保存的日报。" : !items.length ? "暂无可推送会话，请先设置推送名单。" : "仅列出名单允许的会话，每个会话按自己的设置发送一张日报，不改变定时计划。"}</p>
   ${
     dirty || !items.length
       ? ""
       : `<div class="row list-summary"><strong>选择接收会话</strong><button class="link" data-all>${chosen.size === items.length ? "取消全选" : "全选"}</button></div>
    ${items.map((s, i) => `<div class="feed destination">${check(`data-to="${i}" aria-label="${esc(display(s, platforms)[0])}"`, "", chosen.has(s))}${recipient(s, platforms)}<span class="badge" role="status">${esc(results.get(s) || "")}</span></div>`).join("")}
    <button class="primary wide" data-confirm ${chosen.size && !modal.busy ? "" : "disabled"}>${modal.busy ? "正在推送…" : `确认推送至 ${chosen.size} 个会话`}</button>`
   }`;
    if (modal.busy)
      modal.querySelectorAll("button").forEach((el) => (el.disabled = true));
  };
  modal.onclick = async (e) => {
    const d = e.target.closest("button")?.dataset;
    if (!d || modal.busy) return;
    if ("exit" in d) return modal.close();
    if ("to" in d) {
      const item = items[d.to];
      chosen.has(item) ? chosen.delete(item) : chosen.add(item);
    } else if ("all" in d) {
      if (chosen.size === items.length) chosen.clear();
      else items.forEach((item) => chosen.add(item));
    } else if ("confirm" in d && chosen.size) {
      modal.busy = true;
      for (const s of [...chosen]) {
        results.set(s, "正在推送");
        paint();
        try {
          const data = await bridge.apiPost("send", {
            revision,
            target: s.target,
          });
          if (!data.sent) throw new Error("推送失败");
          results.set(s, "已提交");
          chosen.delete(s);
        } catch (err) {
          results.set(s, err.message || "推送失败");
        }
      }
      modal.busy = false;
    }
    paint();
  };
  paint();
  modal.showModal();
}

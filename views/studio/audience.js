import { esc, avatar, check } from "./components.js";

const $ = (s) => document.querySelector(s);
const bridge = window.AstrBotPluginView;
const names = new Map();
export function allowed(settings, item) {
  return settings.delivery_mode === "whitelist"
    ? item.allowlisted
    : !item.blocklisted;
}
export function display(item, platforms) {
  const [bot, kind, ...parts] = item.target.split(":");
  const id = parts.join(":");
  if (platforms[bot] === "AIOCQHTTP" && kind === "GroupMessage") {
    const group = id.split("_").at(-1);
    const name =
      names.get(bot + ":GroupMessage:" + group) || item.label || "群聊";
    return [`${name}(${group})`, group];
  }
  const short = id.length > 18 ? id.slice(0, 6) + "…" + id.slice(-6) : id;
  const type =
    kind === "FriendMessage"
      ? "私聊"
      : kind === "GroupMessage"
        ? "群聊"
        : "会话";
  return [item.label || `${type} · ${short}`, null];
}
function recipient(s, platforms, showBot = true) {
  const [name, id] = display(s, platforms);
  const [bot, kind, ...parts] = s.target.split(":");
  const address = parts.join(":");
  const short =
    address.length > 18
      ? address.slice(0, 6) + "…" + address.slice(-6)
      : address;
  const detail = showBot
    ? bot
    : id
      ? s.label && !name.startsWith(s.label + "(")
        ? s.label
        : "群聊"
      : s.label
        ? short
        : kind === "FriendMessage"
          ? "私聊"
          : "会话";
  return `${avatar(name, id)}<div class="body" title="${esc(s.target)}"><strong>${esc(name)}</strong><p>${esc(detail)}</p></div>`;
}

export function audiencePanel(settings, platforms) {
  const white = settings.delivery_mode === "whitelist";
  const query = $("#filter").value.trim().toLowerCase();
  const members = settings.sessions.filter((s) => allowed(settings, s));
  const enabled = members.filter(
    (s) => s.overrides.enabled ?? settings.defaults.enabled,
  );
  $("#policy-tip").textContent =
    (white
      ? "仅勾选的会话可接收推送。"
      : "勾选的会话将被排除，其余已添加会话可接收推送。") +
    "两份名单独立保存，对手动和定时推送生效。";
  document
    .querySelectorAll("#audience [data-mode]")
    .forEach((b) =>
      b.setAttribute("aria-pressed", b.dataset.mode === settings.delivery_mode),
    );
  const visible = [];
  const rows = settings.sessions
    .map((s, i) => {
      const bot = s.target.split(":")[0];
      const [name] = display(s, platforms);
      if (
        query &&
        ![name, s.label, s.target, platforms[bot]]
          .join(" ")
          .toLowerCase()
          .includes(query)
      )
        return "";
      const ok = allowed(settings, s);
      const scheduled = s.overrides.enabled ?? settings.defaults.enabled;
      visible.push(i);
      return `<div class="recipient-row">
      ${check(`data-member="${i}" aria-label="${white ? "允许" : "排除"} ${esc(name)}"`, "", white ? ok : !ok)}
      <div class="identity">${recipient(s, platforms, false)}</div>
      <div class="platform"><strong>${esc(platforms[bot] || "其他平台")}</strong><p>${esc(bot)}</p></div>
      <button type="button" class="schedule-switch" role="switch" data-schedule="${i}"
        aria-label="${esc(name)} 定时推送" aria-checked="${ok && scheduled}"
        ${ok ? "" : 'disabled title="会话已被名单排除，定时设置已保留"'}><span>${!ok ? "已排除" : scheduled ? "已开启" : "已关闭"}</span></button>
      <div class="actions">
        <button class="link" data-edit="${i}">编辑会话</button>
        <button data-configure="${i}">日报设置</button>
      </div>
    </div>`;
    })
    .join("");
  $("#totals").textContent =
    `${query ? "匹配 " + visible.length + " 个 · " : ""}共 ${settings.sessions.length} 个 · 允许 ${members.length} 个 · 定时开启 ${enabled.length} 个`;
  $("#recipients").innerHTML =
    rows ||
    `<div class="empty">${query ? "没有匹配的会话，请尝试其他名称或编号。" : "还没有会话。点击「添加会话」选择群聊或私聊。"}</div>`;
  const checked = visible.filter(
    (i) => white === allowed(settings, settings.sessions[i]),
  ).length;
  const all = checked === visible.length;
  $("#batch").innerHTML = check(
    'data-batch aria-label="全选当前显示的会话"',
    "",
    all && visible.length > 0,
  );
  const batch = $("#batch button");
  batch.disabled = !visible.length;
  if (checked && !all) {
    batch.setAttribute("aria-checked", "mixed");
    batch.firstElementChild.textContent = "−";
  }
  return visible;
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

export function directory(settings, { platforms, qqBots }, item) {
  const root = $("#directory");
  const white = settings.delivery_mode === "whitelist";
  $("#policy-note").textContent = item
    ? ""
    : "保存后，此会话" +
      (white ? "将加入白名单" : "默认允许推送") +
      "，并沿用默认日报设置。";
  root.innerHTML = `<div class="row"><feed-picker id="bot" aria-label="机器人"></feed-picker><feed-picker id="kind" aria-label="会话类型"></feed-picker></div><div id="address"></div>`;
  const bots = Object.entries(platforms).map(([id, name]) => [
    id,
    name + " · " + id,
  ]);
  const bot = $("#bot"),
    kind = $("#kind");
  bot.set([["", "粘贴完整 UMO"], ...bots], item ? "" : bots[0]?.[0] || "");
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
    const isQQ = qqBots.includes(id);
    kind.hidden = !isQQ;
    $("#raw-address").hidden = isQQ;
    $("#target").placeholder = (id || "平台实例") + ":GroupMessage:会话编号";
    address.innerHTML = "";
    if (!isQQ) return;
    const selected = $("#target").value;
    if (platforms[id] !== "AIOCQHTTP") {
      address.innerHTML =
        '<input id="openid" placeholder="输入对应会话的 OpenID" aria-label="OpenID"><p>群聊请先与机器人互动。也可切换至「粘贴完整 UMO」使用 /sid。</p>';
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
        entries.length
          ? "搜索名称或编号"
          : "暂无可选会话，请切换至粘贴完整 UMO",
      );
    } catch {
      picker.set([], "", "读取失败，请切换至粘贴完整 UMO");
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

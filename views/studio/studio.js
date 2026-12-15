import { esc as escape, gear } from "./components.js";
import {
  display,
  allowed,
  audiencePanel,
  directory,
  openDispatch,
  loadGroupNames,
} from "./audience.js";
import { editColumn } from "./column-settings.js";
import { icon } from "./icons.js";

const bridge = window.AstrBotPluginView;
const $ = (selector) => document.querySelector(selector);
const panel = $("#panel");
let catalog,
  settings,
  revision,
  active = -1,
  tab = "modules",
  editing = false;
let previewTimer,
  previewVersion = 0,
  saved,
  version = 0;

const session = () => settings.sessions[active];
const resolved = () => ({
  ...settings.defaults,
  ...session()?.overrides,
  options: { ...settings.defaults.options, ...session()?.overrides.options },
});
function dispatch() {
  openDispatch(
    settings,
    catalog.platforms,
    revision,
    session(),
    JSON.stringify(settings) !== saved,
  );
}

function error(message = "") {
  $("#error").textContent = message;
  $("#error").hidden = !message;
}

function state() {
  const dirty = JSON.stringify(settings) !== saved;
  $("#state").classList.toggle("pending", dirty);
  $("#state").textContent = dirty ? "未保存" : "已同步";
  $("#save").disabled = !dirty;
}

function changed(preview = true) {
  version++;
  error();
  state();
  render();
  if (preview) queuePreview();
}

function setField(key, value) {
  const target = session()?.overrides ?? settings.defaults;
  if (value === undefined) delete target[key];
  else target[key] = value;
  changed(!["schedules", "enabled"].includes(key));
}

function inheritance(key) {
  if (!session()) return "";
  return Object.hasOwn(session().overrides, key)
    ? `<button class="link" data-reset="${key}">恢复默认</button>`
    : '<span class="source">跟随默认</span>';
}

function toggle(field, value, label) {
  return `<button class="toggle" role="switch" aria-label="${escape(label)}" aria-checked="${value}" data-toggle="${field}"></button>`;
}

function header(title, key) {
  return `<div class="row"><h3>${title}</h3>${inheritance(key)}</div>`;
}

function modulePanel(profile) {
  const enabled = profile.modules;
  const keys = [
    ...enabled,
    ...Object.keys(catalog.columns).filter((k) => !enabled.includes(k)),
  ];
  return (
    header(`已选 ${enabled.length} / ${keys.length} 个栏目`, "modules") +
    "<p>点击齿轮单独设置栏目，用上下箭头调整阅读顺序。</p>" +
    keys
      .map((key, i) => {
        const [name, source] = catalog.columns[key];
        const on = enabled.includes(key);
        return `<div class="feed">${icon(key)}<div class="body"><strong>${escape(name)}</strong><div class="source">${escape(source)}</div></div>
      ${
        on
          ? `<div class="reorder"><button data-move="${i}" data-step="-1" aria-label="上移${name}" ${i === 0 ? "disabled" : ""}>↑</button>
      <button data-move="${i}" data-step="1" aria-label="下移${name}" ${i === enabled.length - 1 ? "disabled" : ""}>↓</button></div>`
          : ""
      }
      <button class="gear" aria-label="${escape(name)}设置" title="${escape(name)}设置" data-column="${key}">${gear}</button>${toggle(key, on, name)}</div>`;
      })
      .join("")
  );
}

function layoutPanel(p) {
  return `<div class="group"><div class="row"><h3>天气地区</h3><button class="link" data-column="weather">管理城市</button></div>
 <p>${[p.location, ...p.location.others].map((s) => escape(s.city)).join(" · ")}</p></div>
    <div class="group">${header("日报风格", "theme")}<div class="chips">
    <button data-theme="dawn" aria-pressed="${p.theme === "dawn"}">☀　晴空日出</button>
    <button data-theme="night" aria-pressed="${p.theme === "night"}">☾　暮色深蓝</button></div></div>
    <div class="group">${header("每栏最多展示", "limit")}<feed-limit value="${p.limit}" max="${catalog.maxItems}" aria-label="每栏最多展示"></feed-limit>
<p>可在栏目齿轮中单独调整上限。长栏目自动续栏，天气按城市数展示。</p></div>
    <div class="group">${header("关注的二游", "games")}<div class="chips">${catalog.games.map((game) => `<button data-game="${escape(game)}" aria-pressed="${p.games.includes(game)}">${escape(game)}</button>`).join("")}</div>
    <p>${p.modules.includes("games") ? "优先展示各游戏最新公告。" : "二游公告已关闭，开启后生效。"}</p></div>`;
}

function schedulePanel(p) {
  const count = settings.sessions.filter(
    (s) =>
      allowed(settings, s) &&
      (s.overrides.enabled ?? settings.defaults.enabled),
  ).length;
  const tip =
    session() && !allowed(settings, session())
      ? "此会话已被名单排除，开启定时也不会发送。"
      : `名单内有 ${count} 个会话已开启定时推送。`;
  return `<div class="group">${header("自动发送", "enabled")}<div class="row"><span>${session() ? "向当前会话推送" : "默认开启推送"}</span>${toggle("enabled", p.enabled, "自动发送")}</div>
  <p>${tip} <button class="link" data-audience>查看推送名单</button></p></div>
  <div class="group">${header("推送计划 · 北京时间", "schedules")}
  ${p.schedules
    .map(
      (slot, i) => `<div class="period"><div class="row">
  <div class="clock"><feed-picker data-time="${i}" data-part="0" aria-label="小时"></feed-picker> : <feed-picker data-time="${i}" data-part="1" aria-label="分钟"></feed-picker></div>
  <button class="link" data-every="${i}">每天</button>${p.schedules.length > 1 ? `<button class="danger" data-delete="${i}">移除</button>` : ""}</div>
  <div class="chips days">${[..."一二三四五六日"].map((day, j) => `<button data-index="${i}" data-day="${j}" aria-label="周${day}" aria-pressed="${slot.days.includes(j)}">${day}</button>`).join("")}</div></div>`,
    )
    .join("")}
  ${p.schedules.length < 8 ? '<button class="link" data-new>＋ 添加时间</button>' : ""}
  <p>高亮日期为发送日。相同时间只推送一次，保存后生效。</p></div>`;
}

function render() {
  const s = session(),
    p = resolved();
  $("#scope").set(
    [
      ["-1", "默认设置"],
      ...settings.sessions.map((item, i) => {
        const [name, id] = display(item, catalog.platforms);
        return [
          String(i),
          name + (id || item.label ? " · " + item.target.split(":")[0] : ""),
          id,
        ];
      }),
    ],
    active,
  );
  $("#edit").hidden = !s;
  $("#hint").textContent = s
    ? "只修改这个会话。未调整的项目会继续跟随默认设置。"
    : "未单独配置的会话沿用默认设置。";
  document
    .querySelectorAll("[data-tab]")
    .forEach((el) => el.setAttribute("aria-pressed", tab === el.dataset.tab));
  if (tab === "audience")
    $("#hint").textContent = "推送名单全局生效，按平台和会话分别控制。";
  panel.innerHTML =
    tab === "audience"
      ? audiencePanel(settings, catalog.platforms)
      : { modules: modulePanel, layout: layoutPanel, schedule: schedulePanel }[
          tab
        ](p);
  panel.querySelectorAll("feed-picker[data-time]").forEach((picker) => {
    const part = Number(picker.dataset.part);
    const values = Array.from({ length: part ? 60 : 24 }, (_, v) =>
      String(v).padStart(2, "0"),
    );
    picker.set(
      values.map((v) => [v, v]),
      p.schedules[picker.dataset.time].time.split(":")[part],
    );
  });
}

function queuePreview(delay = 400) {
  const ticket = ++previewVersion;
  clearTimeout(previewTimer);
  $("#status").textContent = "生成中…";
  $("#zoom").disabled = true;
  $("#image").hidden = true;
  $("#loading").hidden = false;
  $("#loading").textContent = "正在排版…";
  previewTimer = setTimeout(async () => {
    try {
      const { png } = await bridge.apiPost("preview", resolved());
      if (ticket !== previewVersion) return;
      $("#image").src = "data:image/png;base64," + png;
      $("#image").hidden = false;
      $("#loading").hidden = true;
      $("#zoom").disabled = false;
      $("#status").textContent = "横版 · PNG";
    } catch (e) {
      if (ticket !== previewVersion) return;
      $("#status").textContent = "预览失败";
      $("#loading").textContent = e.message || "请刷新预览";
    }
  }, delay);
}

function toggleList(key, value) {
  const list = resolved()[key];
  if (list.includes(value) && list.length === 1)
    return error(
      key === "games" ? "请至少保留一款游戏。" : "请至少保留一个栏目。",
    );
  setField(
    key,
    list.includes(value) ? list.filter((v) => v !== value) : [...list, value],
  );
}

panel.onclick = (event) => {
  const btn = event.target.closest("button");
  if (!btn) return;
  const d = btn.dataset,
    p = resolved(),
    slots = structuredClone(p.schedules);
  if ("column" in d) {
    const key = d.column;
    editColumn(key, catalog, p, (draft, games, location) => {
      const target = session()?.overrides ?? settings.defaults;
      target.options ??= {};
      if (draft) target.options[key] = draft;
      else delete target.options[key];
      for (const [k, val] of key === "weather"
        ? [["location", location]]
        : key === "games"
          ? [["games", games]]
          : []) {
        if (!draft) {
          if (session()) delete target[k];
          else
            target[k] =
              k === "games"
                ? catalog.games.slice(0, 3)
                : { province: "ABJ", city: "北京", others: [] };
        } else if (JSON.stringify(p[k]) !== JSON.stringify(val))
          target[k] = val;
      }
      changed();
    });
    return;
  }
  if ("dispatch" in d) return dispatch();
  if ("audience" in d) {
    tab = "audience";
    return render();
  }
  if ("add" in d) return openEditor(false);
  if ("mode" in d) {
    settings.delivery_mode = d.mode;
    return changed(false);
  }
  if ("member" in d || "batch" in d) {
    const key =
      settings.delivery_mode === "whitelist" ? "allowlisted" : "blocklisted";
    if ("member" in d) {
      const s = settings.sessions[d.member];
      s[key] = !s[key];
    } else settings.sessions.forEach((s) => (s[key] = d.batch === "all"));
    return changed(false);
  }
  if ("configure" in d) {
    active = Number(d.configure);
    tab = "schedule";
    render();
    return queuePreview();
  }
  if ("reset" in d) return setField(d.reset, undefined);
  if ("toggle" in d)
    return d.toggle === "enabled"
      ? setField("enabled", !p.enabled)
      : toggleList("modules", d.toggle);
  if ("move" in d) {
    const list = [...p.modules],
      i = Number(d.move);
    list.splice(i + Number(d.step), 0, ...list.splice(i, 1));
    return setField("modules", list);
  }
  if ("game" in d) return toggleList("games", d.game);
  if ("theme" in d) return setField("theme", d.theme);

  if ("day" in d) {
    const day = Number(d.day),
      days = slots[d.index].days;
    if (days.includes(day) && days.length === 1)
      return error("请至少保留一个发送日。");
    slots[d.index].days = days.includes(day)
      ? days.filter((n) => n !== day)
      : [...days, day].sort();
  } else if ("new" in d)
    slots.push({ time: "18:00", days: [0, 1, 2, 3, 4, 5, 6] });
  else if ("delete" in d) slots.splice(Number(d.delete), 1);
  else if ("every" in d) slots[d.every].days = [0, 1, 2, 3, 4, 5, 6];
  else return;
  setField("schedules", slots);
};

panel.onchange = ({ target }) => {
  if (target.matches("feed-limit")) {
    setField("limit", target.value);
    panel
      .querySelector("feed-limit [role=slider]")
      .focus({ preventScroll: true });
    return;
  }
  if ("time" in target.dataset) {
    const slots = structuredClone(resolved().schedules);
    const selected = slots[target.dataset.time];
    const time = selected.time.split(":");
    time[Number(target.dataset.part)] = target.value;
    selected.time = time.join(":");
    setField("schedules", slots);
  }
};

function openEditor(edit) {
  editing = edit;
  $("#form-title").textContent = edit ? "编辑会话" : "添加会话";
  $("#label").value = edit ? session().label : "";
  $("#target").value = edit ? session().target : "";
  $("#form-error").textContent = "";
  $("#remove").hidden = !edit;
  directory(settings, catalog.platforms, edit ? session() : null);
  $("#session").showModal();
}

$("#session-form").onsubmit = (event) => {
  event.preventDefault();
  const target = $("#target").value.trim(),
    label = $("#label").value.trim();
  if (!/^[^:\s]+:(GroupMessage|FriendMessage|OtherMessage):\S+$/.test(target)) {
    $("#form-error").textContent = "请复制 /sid 返回的完整 UMO。";
    return;
  }
  if (
    settings.sessions.some(
      (item, i) => item.target === target && (!editing || i !== active),
    )
  ) {
    $("#form-error").textContent = "这个会话已存在，请从配置对象中选择。";
    return;
  }
  const member =
    settings.delivery_mode === "whitelist" ? "allowlisted" : "blocklisted";
  const joined = $("#join").getAttribute("aria-checked") === "true";
  const fields = { target, label, [member]: joined };
  if (editing) {
    if (session().target !== target)
      Object.assign(session(), { allowlisted: false, blocklisted: false });
    Object.assign(session(), fields);
  } else
    active =
      settings.sessions.push({
        overrides: {},
        allowlisted: false,
        blocklisted: false,
        ...fields,
      }) - 1;
  $("#session").close();
  changed();
};

$("#remove").onclick = () => {
  settings.sessions.splice(active, 1);
  active = -1;
  $("#session").close();
  changed();
};
$("#cancel").onclick = () => $("#session").close();
$("#edit").onclick = () => openEditor(true);
$("#add").onclick = () => openEditor(false);
$("#scope").onchange = (e) => {
  active = Number(e.target.value);
  error();
  render();
  queuePreview();
};
$("nav").onclick = (e) => {
  if (!e.target.dataset.tab || !settings) return;
  tab = e.target.dataset.tab;
  error();
  render();
};
$("#refresh").onclick = () => (settings ? queuePreview(0) : location.reload());
$("#zoom").onclick = $("#image").onclick = () => {
  $("#full img").src = $("#image").src;
  $("#full").showModal();
  const img = $("#full img");
  img.classList.remove("actual");
  $("#scale").textContent = "原图大小";
  $(".viewport").scrollTo(0, 0);
};
$("#send").onclick = dispatch;
$("#scale").onclick = $("#full img").onclick = () => {
  const actual = $("#full img").classList.toggle("actual");
  $("#scale").textContent = actual ? "适应宽度" : "原图大小";
};
$("#close").onclick = () => $("#full").close();
$("#save").onclick = async () => {
  const current = version;
  $("#save").disabled = true;
  $(".workspace").inert = true;
  try {
    const data = await bridge.apiPost("settings", { settings, revision });
    revision = data.revision;
    saved = JSON.stringify(data.settings);
    if (current === version) settings = data.settings;
    error();
    render();
  } catch (e) {
    error(e.message || "保存失败，请重试。");
  } finally {
    $(".workspace").inert = false;
    state();
  }
};

try {
  await bridge.ready();
  bridge.onContext((ctx) =>
    document.documentElement.classList.toggle("dark", ctx.isDark),
  );
  catalog = await bridge.apiGet("settings");
  ({ settings, revision } = catalog);
  saved = JSON.stringify(settings);
  $("#send").disabled = $("#add").disabled = false;
  loadGroupNames(settings, catalog.platforms, () => {
    if (tab === "audience" || tab === "modules") render();
  });
  state();
  render();
  queuePreview(0);
} catch (e) {
  error("加载失败，请从 AstrBot 扩展功能打开。 " + e.message);
  $("#state").textContent = "未连接";
  $("#loading").textContent = "请刷新重试";
}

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
import { mountFonts } from "./fonts.js";
import { icon } from "./icons.js";

const bridge = window.AstrBotPluginView;
const $ = (selector) => document.querySelector(selector);
const panel = $("#panel");
let catalog,
  settings,
  revision,
  active = -1,
  tab = "modules",
  editing = -1,
  visible = [],
  page = "edition";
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
    page === "edition" ? session() : null,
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
        const subtitle =
          key !== "games"
            ? source
            : profile.games.length
              ? `已关注 ${profile.games.length} 款游戏`
              : "全部二游 · GameHOT";
        const on = enabled.includes(key);
        return `<div class="feed">${icon(key)}<div class="body"><strong>${escape(name)}</strong><div class="source">${escape(subtitle)}</div></div>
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
  const themes = [
    ["dawn", "晴空日出"],
    ["night", "暮色深蓝"],
  ];
  return `<div class="group">${header("日报风格", "theme")}
    <div class="chips themes">${themes
      .map(
        ([key, name]) => `
      <button data-theme="${key}" aria-pressed="${p.theme === key}">
        <svg viewBox="0 0 180 88" aria-hidden="true">
          <rect width="180" height="88" fill="var(--paper)"/>
          <rect width="180" height="29" fill="var(--sky)"/>
          <circle cx="120" cy="16" r="10" fill="var(--sun)"/>
          ${key === "night" ? '<circle cx="125" cy="13" r="9" fill="var(--sky)"/>' : ""}
          <path fill="var(--ridge)" d="M37 29 Q77 8 122 20 T180 29Z"/>
          <path fill="var(--hill)" d="M0 29 Q45 14 95 24 T180 29Z"/>
          <rect x="8" y="9" width="30" height="6" rx="2" fill="var(--headline)"/>
          ${["#ffe6ae", "#c9e0ff", "#e3d3ff"]
            .map(
              (color, i) => `
            <g transform="translate(${7 + i * 57} 35)">
              <rect width="52" height="46" rx="4" fill="var(--sheet)"/>
              <rect width="52" height="9" rx="3" fill="${color}"/>
              <path d="M6 17h39 M6 23h29 M6 32h39 M6 38h23" stroke="var(--text)" stroke-linecap="round" stroke-width="2"/>
            </g>`,
            )
            .join("")}
        </svg>${name}
      </button>`,
      )
      .join("")}</div></div>
    <div class="group">${header("日报字体", "font")}
      <div class="font-controls">
        <feed-picker id="report-font" aria-label="日报字体" search="搜索字体名或文件名"></feed-picker>
        <button id="upload-font" type="button">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 16V3m-5 5 5-5 5 5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/></svg>
          上传字体
        </button>
        <input type="file" id="font-file" hidden accept=".ttf,.otf,.ttc" />
      </div>
      <p id="font-note" role="status">可搜索机器人所在系统的字体，或上传 TTF、OTF、TTC（最大 32 MiB）。</p>
    </div>
    <div class="group">${header("每栏最多展示", "limit")}<feed-limit value="${p.limit}" max="${catalog.maxItems}" aria-label="每栏最多展示"></feed-limit>
    <p>长栏目会自动续栏。各栏目可通过齿轮单独设置上限。</p></div>`;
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
  <p>${tip}</p></div>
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
  $("#edition").hidden = page !== "edition";
  $("#audience").hidden = page !== "audience";
  document
    .querySelectorAll("[data-page]")
    .forEach((el) => el.setAttribute("aria-pressed", page === el.dataset.page));
  if (page === "audience") {
    visible = audiencePanel(settings, catalog.platforms);
    return;
  }
  const s = session(),
    p = resolved();
  $("#scope").set(
    [
      ["-1", "默认设置"],
      ...settings.sessions.map((item, i) => {
        const [name, id] = display(item, catalog.platforms);
        return [String(i), name + " · " + item.target.split(":")[0], id];
      }),
    ],
    active,
  );
  $("#hint").textContent = s
    ? "只修改这个会话。未调整的项目会继续跟随默认设置。"
    : settings.sessions.length
      ? "未单独配置的会话沿用默认设置。"
      : "所有会话沿用默认设置。可在「推送名单」添加会话。";
  document
    .querySelectorAll("[data-tab]")
    .forEach((el) => el.setAttribute("aria-pressed", tab === el.dataset.tab));
  panel.innerHTML = {
    modules: modulePanel,
    layout: layoutPanel,
    schedule: schedulePanel,
  }[tab](p);
  if (tab === "layout")
    mountFonts(panel, p.font, (value) => setField("font", value));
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

const previews = new Map();
const pending = new Map();

async function previewImage(profile, refresh) {
  const { modules, theme, limit, options, location, games } = profile;
  const key = JSON.stringify([
    modules,
    theme,
    profile.font,
    limit,
    modules.map((k) => options[k] ?? catalog.initialOptions),
    modules.includes("weather") ? location : null,
    modules.includes("games") ? games : null,
  ]);
  const saved = previews.get(key);
  if (!refresh && saved?.expires > Date.now()) return saved.src;
  if (pending.has(key)) return pending.get(key);

  const job = bridge
    .apiPost("preview", { ...profile, refresh })
    .then(({ jpeg, ttl }) => {
      const src = "data:image/jpeg;base64," + jpeg;
      const drop = (k) => {
        clearTimeout(previews.get(k)?.timer);
        previews.delete(k);
      };
      drop(key);
      const lifetime = ttl * 1000;
      if (lifetime > 0 && src.length <= 12000000) {
        const timer = setTimeout(() => drop(key), lifetime);
        previews.set(key, { src, expires: Date.now() + lifetime, timer });
        while (
          previews.size > 3 ||
          [...previews.values()].reduce((n, item) => n + item.src.length, 0) >
            12000000
        )
          drop(previews.keys().next().value);
      }
      return src;
    })
    .finally(() => pending.delete(key));
  pending.set(key, job);
  return job;
}

function queuePreview(delay = 400, refresh = false) {
  const ticket = ++previewVersion;
  clearTimeout(previewTimer);
  $("#status").textContent = "生成中…";
  $("#refresh").disabled = true;
  $("#zoom").disabled = true;
  $("#loading").hidden = !$("#image").hidden;
  $("#loading").textContent = "正在排版…";
  previewTimer = setTimeout(async () => {
    try {
      const src = await previewImage(resolved(), refresh);
      if (ticket !== previewVersion) return;
      if ($("#image").getAttribute("src") !== src) $("#image").src = src;
      $("#image").hidden = false;
      $("#loading").hidden = true;
      $("#zoom").disabled = false;
      $("#status").textContent = "横版 · JPG";
    } catch (e) {
      if (ticket !== previewVersion) return;
      $("#image").hidden = true;
      $("#image").removeAttribute("src");
      $("#loading").hidden = false;
      $("#status").textContent = "预览失败";
      $("#loading").textContent = e.message || "请刷新预览";
    } finally {
      if (ticket === previewVersion) $("#refresh").disabled = false;
    }
  }, delay);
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
                ? []
                : { province: "ABJ", city: "北京", others: [] };
        } else if (JSON.stringify(p[k]) !== JSON.stringify(val))
          target[k] = val;
      }
      changed();
    });
    return;
  }
  if ("reset" in d) return setField(d.reset, undefined);
  if ("toggle" in d) {
    const key = d.toggle;
    if (key === "enabled") return setField("enabled", !p.enabled);
    const selected = p.modules.includes(key);
    if (selected && p.modules.length === 1)
      return error("请至少保留一个栏目。");
    return setField(
      "modules",
      selected ? p.modules.filter((k) => k !== key) : [...p.modules, key],
    );
  }
  if ("move" in d) {
    const list = [...p.modules],
      i = Number(d.move);
    list.splice(i + Number(d.step), 0, ...list.splice(i, 1));
    return setField("modules", list);
  }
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

function showPage(next) {
  page = next;
  error();
  render();
  if (page === "edition") queuePreview(0);
  window.scrollTo(0, 0);
}
$(".pages").onclick = (e) => {
  const next = e.target.closest("[data-page]")?.dataset.page;
  if (settings && next && page !== next) showPage(next);
};
$("#filter").oninput = () => {
  visible = audiencePanel(settings, catalog.platforms);
};
$("#audience").onclick = (e) => {
  const button = e.target.closest("button");
  if (!button || !settings) return;
  const d = button.dataset;
  if (button.id === "add") return openEditor(-1);
  if ("edit" in d) return openEditor(Number(d.edit));
  if ("configure" in d) {
    active = Number(d.configure);
    tab = "modules";
    return showPage("edition");
  }
  if ("schedule" in d) {
    const item = settings.sessions[Number(d.schedule)];
    if (!allowed(settings, item)) return;
    item.overrides.enabled = !(
      item.overrides.enabled ?? settings.defaults.enabled
    );
    changed(false);
    document
      .querySelector(`[data-schedule="${d.schedule}"]`)
      ?.focus({ preventScroll: true });
    return;
  }
  if ("mode" in d) settings.delivery_mode = d.mode;
  else if ("member" in d || "batch" in d) {
    const key =
      settings.delivery_mode === "whitelist" ? "allowlisted" : "blocklisted";
    const rows = "member" in d ? [Number(d.member)] : visible;
    const next = button.getAttribute("aria-checked") !== "true";
    for (const i of rows) settings.sessions[i][key] = next;
  } else return;
  changed(false);
  if ("member" in d)
    document
      .querySelector(`[data-member="${d.member}"]`)
      ?.focus({ preventScroll: true });
};

function openEditor(index) {
  editing = index;
  const item = settings.sessions[index];
  $("#form-title").textContent = item ? "编辑会话" : "添加会话";
  $("#label").value = item?.label || "";
  $("#target").value = item?.target || "";
  $("#form-error").textContent = "";
  $("#remove").hidden = !item;
  directory(settings, catalog, item);
  $("#session").showModal();
}
$("#session-form").onsubmit = (event) => {
  event.preventDefault();
  const target = $("#target").value.trim(),
    label = $("#label").value.trim();
  if (!/^[^:\s]+:(GroupMessage|FriendMessage|OtherMessage):\S+$/.test(target)) {
    $("#form-error").textContent =
      "请选择会话、填写 OpenID 或粘贴 /sid 返回的完整 UMO。";
    return;
  }
  if ($("#bot").value && target.split(":")[0] !== $("#bot").value) {
    $("#form-error").textContent =
      "会话与所选机器人不一致，请核对 /sid 的完整结果。";
    return;
  }
  if (
    settings.sessions.some((item, i) => item.target === target && i !== editing)
  ) {
    $("#form-error").textContent = "会话已在名单中，请直接编辑。";
    return;
  }
  if (editing >= 0) {
    const item = settings.sessions[editing];
    if (item.target !== target)
      Object.assign(item, { allowlisted: false, blocklisted: false });
    Object.assign(item, { target, label });
  } else {
    settings.sessions.push({
      target,
      label,
      overrides: {},
      allowlisted: settings.delivery_mode === "whitelist",
      blocklisted: false,
    });
  }
  $("#filter").value = "";
  $("#session").close();
  changed(false);
};
$("#remove").onclick = () => {
  if (editing < 0) return;
  settings.sessions.splice(editing, 1);
  if (active === editing) active = -1;
  else if (active > editing) active--;
  $("#session").close();
  changed(false);
};
$("#cancel").onclick = () => $("#session").close();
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
$("#refresh").onclick = () =>
  settings ? queuePreview(0, true) : location.reload();
$("#zoom").onclick = $("#image").onclick = () => {
  if ($("#zoom").disabled) return;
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
$("#full").addEventListener("close", () =>
  $("#full img").removeAttribute("src"),
);
$("#close").onclick = () => $("#full").close();
$("#save").onclick = async () => {
  const current = version;
  $("#save").disabled = true;
  $("main").inert = true;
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
    $("main").inert = false;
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
  if (catalog.deliveryWarning) {
    $("#delivery-warning").textContent = catalog.deliveryWarning;
    $("#delivery-warning").hidden = false;
  }
  saved = JSON.stringify(settings);
  $("#send").disabled = $("#add").disabled = false;
  loadGroupNames(settings, catalog.platforms, () => {
    if (page === "audience" || tab === "modules") render();
  });
  state();
  render();
  queuePreview(0);
} catch (e) {
  error("加载失败，请从 AstrBot 扩展功能打开。 " + e.message);
  $("#state").textContent = "未连接";
  $("#loading").textContent = "请刷新重试";
}

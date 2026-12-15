import { esc, chip, check } from "./components.js";
import { icon } from "./icons.js";
import "./game-scope.js";

export function editColumn(key, catalog, profile, save) {
  const modal = document.querySelector("#column-settings");
  const draft = structuredClone({
    ...catalog.initialOptions,
    ...profile.options[key],
  });
  const { others = [], ...primary } = profile.location;
  const stations = [primary, ...others];
  let location = { ...primary };
  const group = (name, html) =>
    `<div class="group"><h3>${name}</h3><div class="chips">${html}</div></div>`;
  const pick = (field, values, labels) =>
    values
      .map((v, i) =>
        chip(
          `data-field="${field}" data-value="${esc(JSON.stringify(v))}"`,
          labels?.[i] ?? v,
          draft[field] === v,
        ),
      )
      .join("");
  const flag = (field, label) =>
    check(`data-flag="${field}"`, label, draft[field]);
  const choices = (key, values, list) =>
    values
      .map((v) =>
        chip(`data-list="${key}" data-name="${esc(v)}"`, v, list.includes(v)),
      )
      .join("");
  const sections = [];
  if (key === "weather") {
    sections.push(
      group(
        "天气地区",
        '<div class="station-list" id="stations"></div><feed-picker aria-label="省份" id="local-province"></feed-picker><feed-picker aria-label="城市" id="local-city"></feed-picker><button class="link" id="add-city">＋ 添加城市</button>',
      ),
    );
  } else {
    if (key === "games") {
      sections.push('<feed-game-scope class="group"></feed-game-scope>');
      sections.push(
        group(
          "资讯时间范围",
          pick(
            "days",
            [1, 3, 7, 14],
            ["近 24 小时", "近 3 天", "近 7 天", "近 14 天"],
          ),
        ),
      );
    }
    if (key === "digital")
      sections.push(
        group(
          "产品品类",
          choices("families", catalog.initialOptions.families, draft.families),
        ),
      );
    if (key === "ai")
      sections.push(
        group(
          "AIHOT 内容",
          pick("selected", [false, true], ["最新动态", "只看精选"]),
        ),
      );
    if (key === "news")
      sections.push(
        group(
          "新闻顺序",
          pick("priority", [false, true], ["最新发布", "要闻优先"]),
        ),
      );
    if (
      ["news", "ai", "tech", "dev", "digital", "finance", "sports"].includes(
        key,
      )
    )
      sections.push(
        group(
          "发布时间",
          pick("hours", [6, 12, 24], ["近 6 小时", "近 12 小时", "近 24 小时"]),
        ),
      );
    if (key === "steam") {
      sections.push(
        group(
          "最低降幅",
          pick(
            "discount",
            [0, 25, 50, 75, 90],
            ["不限", "25%", "50%", "75%", "90%"],
          ),
        ),
      );
      sections.push(
        group(
          "价格上限",
          pick(
            "price",
            [0, 30, 60, 100, 200],
            ["不限", "¥30", "¥60", "¥100", "¥200"],
          ),
        ),
      );
      sections.push(
        group(
          "排列顺序",
          pick(
            "sort",
            ["store", "discount", "price"],
            ["商店推荐", "降幅优先", "低价优先"],
          ),
        ),
      );
    }
    if (key === "bili")
      sections.push(
        group(
          "最低播放量",
          pick("plays", [0, 10, 50, 100], ["不限", "10 万", "50 万", "100 万"]),
        ),
      );
    if (key === "anime")
      sections.push(
        group(
          "排播范围",
          pick("pending", [false, true], ["今日全部", "仅待播"]),
        ),
      );
    if (key === "epic")
      sections.push(
        group(
          "限免范围",
          pick("upcoming", [true, false], ["含预告", "仅正在限免"]),
        ),
      );
    sections.push(
      `<div class="group"><h3>最多展示</h3>
      <feed-limit value="${draft.limit}" max="${catalog.maxItems}" inherit="${profile.limit}" aria-label="${esc(catalog.columns[key][0])}最多展示"></feed-limit>
      <p>实际条数取决于来源更新和筛选结果。</p></div>`,
    );
  }
  const hasImages = [
    "digital",
    "steam",
    "epic",
    "games",
    "bili",
    "anime",
  ].includes(key);
  if (key === "weather") {
    sections.push(
      group(
        "今日预报",
        flag("covers", "天气图标") +
          flag("forecast_wind", "预报风况") +
          flag("detail", "日出日落"),
      ),
      `<div class="group observed"><div class="row"><h3>实时天气</h3>${flag("live", "显示实况")}</div>
      <p>显示实时气温和观测时间。满 3 小时或跨日的实况会自动隐藏。</p>
      <div class="observations" ${draft.live ? "" : "hidden"}>${[
        ["feels_like", "体感温度"],
        ["humidity", "相对湿度"],
        ["live_wind", "实时风况"],
        ["wind_speed", "风速"],
        ["rain", "降水量"],
        ["pressure", "气压"],
      ]
        .map(([field, label]) => flag(field, label))
        .join("")}</div></div>`,
    );
  } else {
    const details = {
      steam: "原价与立省金额",
      epic: "原价与补充时间",
      bili: "UP 主",
    };
    const notes = {
      steam: "折扣价与截止时间",
      epic: "限免状态与时间",
      bili: "分区与播放量",
      games: "媒体与日期",
      anime: "开播时间与集数",
      news: "发布时间",
      sports: "发布时间",
      finance: "发布时间",
    };
    sections.push(
      group(
        "展示内容",
        (key === "anime" ? "" : flag("detail", details[key] ?? "内容摘要")) +
          flag("show_note", notes[key] ?? "来源与时间") +
          (hasImages
            ? flag("covers", key === "games" ? "专区封面" : "封面")
            : ""),
      ),
    );
  }
  if (key !== "weather")
    sections.push(`<div class="group"><h3>关键词筛选</h3><p>空格或逗号分隔，匹配任一词，排除优先。</p>
 <input aria-label="包含关键词" placeholder="仅包含，例如 苹果 华为" maxlength="120" data-text="include" value="${esc(draft.include)}">
 <input aria-label="排除关键词" placeholder="排除，例如 爆料 传闻" maxlength="120" data-text="exclude" value="${esc(draft.exclude)}"></div>`);
  modal.innerHTML = `<div class="row"><div class="brand">${icon(key)}<h2>${esc(catalog.columns[key][0])}设置</h2></div><button class="link" data-reset>恢复默认</button></div>
 ${sections.join("")}<p role="alert"></p><div class="actions modal-actions"><button data-cancel>取消</button><button data-apply class="primary">应用设置</button></div>`;
  const scope = modal.querySelector("feed-game-scope");
  scope?.configure(catalog.gameGroups, profile.games);
  const alert = modal.querySelector("[role=alert]");
  modal.onchange = (e) => {
    if (e.target.matches("feed-limit")) draft.limit = e.target.value;
  };
  modal.oninput = (e) => {
    if (e.target.dataset.text) draft[e.target.dataset.text] = e.target.value;
  };
  modal.onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    const d = b.dataset;
    if ("cancel" in d) return modal.close();
    if ("reset" in d || "apply" in d) {
      if ("apply" in d && !stations.length)
        return (alert.textContent = "请至少添加一个城市。");
      modal.close();
      return save("reset" in d ? null : draft, scope?.value ?? profile.games, {
        ...stations[0],
        others: stations.slice(1),
      });
    }
    if (d.flag) {
      draft[d.flag] = !draft[d.flag];
      b.setAttribute("aria-checked", draft[d.flag]);
      if (d.flag === "live")
        modal.querySelector(".observations").hidden = !draft.live;
      b.firstElementChild.textContent = draft[d.flag] ? "✓" : "";
    } else if (d.field) {
      draft[d.field] = JSON.parse(d.value);
      b.parentNode
        .querySelectorAll("button")
        .forEach((el) => el.setAttribute("aria-pressed", el === b));
    } else if (d.list) {
      const list = draft.families;
      if (list.length === 1 && list.includes(d.name))
        return (alert.textContent = "请至少保留一个选项。");
      if (list.includes(d.name)) list.splice(list.indexOf(d.name), 1);
      else list.push(d.name);
      b.setAttribute("aria-pressed", list.includes(d.name));
      alert.textContent = "";
    }
  };
  modal.showModal();
  if (key === "weather") {
    const province = modal.querySelector("#local-province"),
      city = modal.querySelector("#local-city");
    const list = modal.querySelector("#stations");
    function showStations() {
      list.innerHTML =
        stations
          .map(
            (s, i) =>
              `<div class="row"><span>${esc(catalog.provinces[s.province])} · <b>${esc(s.city)}</b></span><div><button class="link" data-up="${i}" ${i ? "" : "disabled"}>上移</button> <button class="danger" data-remove="${i}">移除</button></div></div>`,
          )
          .join("") +
        "<p>最多 6 个城市，按列表顺序展示。选择城市后点「添加城市」。</p>";
    }
    showStations();
    list.onclick = (e) => {
      const d = e.target.dataset;
      if ("remove" in d) stations.splice(Number(d.remove), 1);
      if ("up" in d)
        stations.splice(
          Number(d.up) - 1,
          0,
          ...stations.splice(Number(d.up), 1),
        );
      showStations();
    };
    modal.querySelector("#add-city").onclick = () => {
      if (!location.city || city.trigger.disabled)
        return (alert.textContent = "请先选择城市。");
      if (
        stations.some(
          (s) => s.province === location.province && s.city === location.city,
        )
      )
        return (alert.textContent = "该城市已添加。");
      if (stations.length >= 6)
        return (alert.textContent = "最多支持 6 个城市。");
      stations.push({ ...location });
      alert.textContent = "";
      showStations();
    };
    province.set(Object.entries(catalog.provinces), location.province);
    async function refresh() {
      const code = province.value;
      city.set([], "", "读取中…");
      try {
        const data = await window.AstrBotPluginView.apiGet("cities", {
          province: code,
        });
        if (code !== province.value) return;
        if (!data.cities.includes(location.city))
          location.city = data.cities[0];
        city.set(
          data.cities.map((c) => [c, c]),
          location.city,
        );
        alert.textContent = "";
      } catch {
        city.set([], "", "读取失败");
        alert.textContent = "暂时无法加载气象站。";
      }
    }
    province.onchange = () => {
      location.province = province.value;
      location.city = "";
      refresh();
    };
    city.onchange = () => (location.city = city.value);
    refresh();
  }
}

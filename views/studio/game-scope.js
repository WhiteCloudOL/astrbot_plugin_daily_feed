import { chip, esc } from "./components.js";

const searchable = (value) =>
  value.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

class FeedGameScope extends HTMLElement {
  configure(groups, selected) {
    const choices = new Set(selected);
    let filtered = choices.size > 0;
    let selectedOnly = false;
    const entries = Object.entries(groups);
    const total = entries.reduce(
      (count, [, g]) => count + Object.keys(g).length,
      0,
    );
    this.innerHTML = `
      <div class="row"><h3>资讯范围</h3><div class="chips game-mode">
        ${chip('data-mode="all"', "全部二游", !filtered)}
        ${chip('data-mode="selected"', "指定游戏", filtered)}
      </div></div>
      <p class="all-hint">直接阅读二游区的媒体报道和行业动态，新游戏也能入选。</p>
      <div class="game-filter">
        <input aria-label="搜索游戏" placeholder="搜索 ${total} 款游戏或简称，例如 终末地、星铁" maxlength="60" autocomplete="off">
        <div class="row game-tools"><span aria-live="polite"></span>
          <button type="button" class="link" data-selected>只看已选</button>
          <button type="button" class="link" data-clear>清空</button>
        </div>
        <div class="game-list" role="group" aria-label="可选游戏">
          ${entries
            .map(
              ([name, options]) => `<section><h4>${esc(name)}</h4>
          <div class="chips">${Object.entries(options)
            .map(([title, aliases]) =>
              chip(
                `data-name="${esc(title)}" data-search="${esc([title, ...aliases].map(searchable).join(" "))}"`,
                title,
                choices.has(title),
              ),
            )
            .join("")}</div></section>`,
            )
            .join("")}
          <p class="no-match" hidden>没有匹配的游戏，试试简称或切回「全部二游」。</p>
        </div>
        <p class="pick-hint">请至少选择一款游戏。</p>
      </div>`;
    const find = (selector) => this.querySelector(selector);
    const input = find("input");
    const list = find(".game-list");
    const refresh = () => {
      this.value = filtered ? [...choices] : [];
      find(".all-hint").hidden = filtered;
      find(".game-filter").hidden = !filtered;
      find("[data-mode=all]").setAttribute("aria-pressed", !filtered);
      find("[data-mode=selected]").setAttribute("aria-pressed", filtered);
      this.closest("feed-modal").querySelector("[data-apply]").disabled =
        filtered && !choices.size;
      if (!filtered) return;
      if (!choices.size) selectedOnly = false;
      const query = searchable(input.value);
      let matches = 0;
      for (const section of list.querySelectorAll("section")) {
        const before = matches;
        for (const button of section.querySelectorAll("button")) {
          const active = choices.has(button.dataset.name);
          button.setAttribute("aria-pressed", active);
          button.hidden =
            (selectedOnly && !active) || !button.dataset.search.includes(query);
          if (!button.hidden) matches++;
        }
        section.hidden = before === matches;
      }
      find(".pick-hint").hidden = choices.size > 0;
      find(".no-match").hidden = matches > 0;
      find(".game-tools span").textContent =
        `已选 ${choices.size} / ${total} 款`;
      find("[data-selected]").textContent = selectedOnly
        ? "查看全部"
        : "只看已选";
      find("[data-selected]").disabled = find("[data-clear]").disabled =
        !choices.size;
    };
    input.oninput = () => {
      list.scrollTop = 0;
      refresh();
    };
    this.onclick = (event) => {
      const button = event.target.closest("button");
      if (!button) return;
      const d = button.dataset;
      if (d.mode) filtered = d.mode === "selected";
      else if (d.name)
        choices.has(d.name) ? choices.delete(d.name) : choices.add(d.name);
      else {
        if ("clear" in d) choices.clear();
        else if ("selected" in d) selectedOnly = !selectedOnly;
        list.scrollTop = 0;
        input.value = "";
      }
      refresh();
    };
    refresh();
  }
}
customElements.define("feed-game-scope", FeedGameScope);

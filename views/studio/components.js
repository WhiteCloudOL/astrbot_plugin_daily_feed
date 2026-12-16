export const esc = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
export const chip = (attr, text, active) =>
  `<button type="button" ${attr} aria-pressed="${active}">${esc(text)}</button>`;
export const check = (attr, text, active) =>
  `<button type="button" class="check" role="checkbox" aria-checked="${active}" ${attr}><span>${active ? "✓" : ""}</span>${esc(text)}</button>`;
export const gear = `<svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.8" aria-hidden="true"><path d="M10 2h4l.7 2.6 2.3 1.3 2.6-.7 2 3.5-1.9 2v2.6l1.9 2-2 3.5-2.6-.7-2.3 1.3L14 22h-4l-.7-2.6L7 18.1l-2.6.7-2-3.5 1.9-2v-2.6l-1.9-2 2-3.5 2.6.7 2.3-1.3Z"/><circle cx="12" cy="12" r="3.3"/></svg>`;
export function avatar(name, id) {
  const src = /^[0-9]{1,20}$/.test(id)
    ? `<img loading="lazy" referrerpolicy="no-referrer" alt="" src="https://p.qlogo.cn/gh/${id}/${id}/100">`
    : "";
  return `<span class="avatar">${esc([...name][0] || "群")}${src}</span>`;
}
document.addEventListener(
  "error",
  (e) => {
    if (e.target.closest?.(".avatar")) e.target.remove();
  },
  true,
);

let popup = null;
function dismiss() {
  popup?.close();
  popup = null;
}
document.addEventListener(
  "pointerdown",
  (e) => {
    if (popup && !popup.contains(e.target)) dismiss();
  },
  true,
);
document.addEventListener(
  "keydown",
  (e) => {
    if (e.key === "Escape" && popup) {
      e.stopImmediatePropagation();
      const p = popup;
      dismiss();
      p.trigger.focus();
    }
  },
  true,
);
window.addEventListener("resize", dismiss);
document.addEventListener(
  "scroll",
  (e) => {
    if (popup && !popup.contains(e.target)) dismiss();
  },
  true,
);

class FeedPicker extends HTMLElement {
  entries = [];
  value = "";
  connectedCallback() {
    this.trigger = document.createElement("button");
    this.trigger.type = "button";
    this.trigger.className = "pick";
    this.trigger.setAttribute("aria-haspopup", "listbox");
    this.trigger.setAttribute(
      "aria-label",
      this.getAttribute("aria-label") || "选择",
    );
    this.trigger.onclick = () => (this === popup ? dismiss() : this.open());
    this.replaceChildren(this.trigger);
    this.set([], "", "请选择");
  }
  disconnectedCallback() {
    if (popup === this) dismiss();
  }
  set(entries, value, placeholder = "请选择", disabled = false) {
    if (popup === this) dismiss();
    this.entries = entries;
    this.value = String(value);
    const row = entries.find((r) => String(r[0]) === this.value);
    this.trigger.innerHTML = `${row?.[2] ? avatar(row[1], row[2]) : ""}<span>${esc(row?.[1] || placeholder)}</span><b>⌄</b>`;
    this.trigger.disabled = disabled || !entries.length;
    this.trigger.setAttribute("aria-expanded", "false");
  }
  close() {
    this.menu?.remove();
    this.trigger.setAttribute("aria-expanded", "false");
  }
  open() {
    dismiss();
    popup = this;
    this.trigger.setAttribute("aria-expanded", "true");
    const menu = (this.menu = document.createElement("div"));
    menu.className = "options";
    const search = this.entries.length > 7 || this.hasAttribute("search");
    menu.innerHTML =
      (search
        ? `<input class="search" placeholder="${esc(this.getAttribute("search") || "输入名称或编号搜索")}" aria-label="筛选选项" autocomplete="off">`
        : "") + '<div class="choices" role="listbox"></div>';
    this.append(menu);
    const rect = this.trigger.getBoundingClientRect();
    const below = innerHeight - rect.bottom - 16;
    const up = below < 235 && rect.top > below;
    const width = Math.min(innerWidth - 24, Math.max(156, rect.width));
    Object.assign(menu.style, {
      left: Math.min(rect.left, innerWidth - width - 12) + "px",
      width: width + "px",
      maxHeight: Math.min(330, up ? rect.top - 16 : below) + "px",
      [up ? "bottom" : "top"]:
        (up ? innerHeight - rect.top + 5 : rect.bottom + 5) + "px",
    });
    const choices = menu.querySelector(".choices");
    const list = (term = "") => {
      choices.innerHTML =
        this.entries
          .map(([key, label, id], i) =>
            String(label).toLowerCase().includes(term.toLowerCase())
              ? `<button type="button" role="option" aria-selected="${String(key) === this.value}" data-choice="${i}">${id ? avatar(label, id) : ""}<span>${esc(label)}</span></button>`
              : "",
          )
          .join("") || "<p>没有匹配项</p>";
    };
    list();
    const input = menu.querySelector("input");
    if (input) {
      // Blurring a search field must not commit the previous selection.
      input.onchange = (event) => event.stopPropagation();
      input.oninput = () => list(input.value);
      input.focus({ preventScroll: true });
    } else
      (
        choices.querySelector("[aria-selected=true]") ||
        choices.querySelector("button")
      )?.focus({ preventScroll: true });
    menu.onclick = (e) => {
      const el = e.target.closest("[data-choice]");
      if (!el) return;
      const value = this.entries[Number(el.dataset.choice)][0];
      dismiss();
      this.set(this.entries, value);
      this.trigger.focus({ preventScroll: true });
      this.dispatchEvent(new Event("change", { bubbles: true }));
    };
    menu.onkeydown = (e) => {
      const buttons = [...choices.children];
      const index = buttons.indexOf(document.activeElement);
      if (["ArrowDown", "ArrowUp"].includes(e.key)) {
        e.preventDefault();
        buttons[
          Math.max(
            0,
            Math.min(
              buttons.length - 1,
              index + (e.key === "ArrowUp" ? -1 : 1),
            ),
          )
        ]?.focus();
      } else if (e.key === "Enter" && input === e.target) {
        e.preventDefault();
        buttons[0]?.click();
      } else if (e.key === "Tab") dismiss();
    };
  }
}
customElements.define("feed-picker", FeedPicker);

class FeedLimit extends HTMLElement {
  connectedCallback() {
    const max = Number(this.getAttribute("max"));
    const inherited = Number(this.getAttribute("inherit"));
    this.value = Number(this.getAttribute("value"));
    this.innerHTML = `<div class="row limit-toolbar">
      ${inherited ? '<button type="button" class="inherit-limit">跟随统一设置</button>' : "<span>统一上限</span>"}
      <strong></strong></div>
      <div class="limit-track" tabindex="0" role="slider" aria-valuemin="1" aria-valuemax="${max}">
        <div class="limit-rail"><i></i></div>
      </div>
      <div class="limit-scale" aria-hidden="true">${[1, 5, 10, 15, max].map((n) => `<span style="left:${((n - 1) * 100) / (max - 1)}%">${n}</span>`).join("")}</div>`;
    const track = this.querySelector(".limit-track");
    const reset = this.querySelector("button");
    track.setAttribute("aria-label", this.getAttribute("aria-label"));
    const paint = (next) => {
      const n = next || inherited;
      this.style.setProperty("--level", ((n - 1) * 100) / (max - 1) + "%");
      this.querySelector("strong").textContent = n + " 条";
      reset?.setAttribute("aria-pressed", next === 0);
      track.setAttribute("aria-valuenow", n);
      track.setAttribute(
        "aria-valuetext",
        (next ? "" : "跟随统一设置，") + n + " 条",
      );
    };
    const commit = (next) => {
      paint(next);
      if (next === this.value) return;
      this.value = next;
      this.dispatchEvent(new Event("change", { bubbles: true }));
    };
    paint(this.value);
    if (reset) reset.onclick = () => commit(this.value ? 0 : inherited);
    const position = (e) => {
      const rect = track.getBoundingClientRect();
      const fraction = Math.min(
        1,
        Math.max(0, (e.clientX - rect.left) / rect.width),
      );
      return 1 + Math.round(fraction * (max - 1));
    };
    track.onpointerdown = (e) => {
      if (!e.isPrimary || e.button !== 0) return;
      track.setPointerCapture(e.pointerId);
      paint(position(e));
    };
    track.onpointermove = (e) => {
      if (track.hasPointerCapture(e.pointerId)) paint(position(e));
    };
    track.onpointerup = (e) => {
      if (track.hasPointerCapture(e.pointerId)) commit(position(e));
    };
    track.onlostpointercapture = () => paint(this.value);
    track.onkeydown = (e) => {
      const n = this.value || inherited;
      const values = {
        ArrowLeft: n - 1,
        ArrowDown: n - 1,
        ArrowRight: n + 1,
        ArrowUp: n + 1,
        PageDown: n - 5,
        PageUp: n + 5,
        Home: 1,
        End: max,
      };
      if (!Object.hasOwn(values, e.key)) return;
      e.preventDefault();
      commit(Math.min(max, Math.max(1, values[e.key])));
    };
  }
}
customElements.define("feed-limit", FeedLimit);

class FeedModal extends HTMLElement {
  connectedCallback() {
    this.setAttribute("role", "dialog");
    this.setAttribute("aria-modal", "true");
    this.tabIndex = -1;
    this.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !this.busy) this.close();
      if (e.key === "Tab") {
        const items = [
          ...this.querySelectorAll(
            "button:enabled,input:enabled,[role=slider]",
          ),
        ].filter((el) => el.offsetWidth);
        if (!items.length) return;
        if (e.shiftKey && document.activeElement === items[0]) {
          e.preventDefault();
          items.at(-1).focus();
        } else if (!e.shiftKey && document.activeElement === items.at(-1)) {
          e.preventDefault();
          items[0].focus();
        }
      }
    });
  }
  showModal() {
    dismiss();
    this.previous = document.activeElement;
    document.querySelector("main").inert = true;
    document.body.classList.add("modal-open");
    this.hidden = false;
    this.scrollTop = 0;
    this.focus();
  }
  close() {
    if (this.busy) return;
    dismiss();
    this.hidden = true;
    document.body.classList.remove("modal-open");
    document.querySelector("main").inert = false;
    this.previous?.focus({ preventScroll: true });
    this.dispatchEvent(new Event("close"));
  }
}
customElements.define("feed-modal", FeedModal);

const bridge = window.AstrBotPluginView;
let library;

export function mountFonts(panel, current, select) {
  const picker = panel.querySelector("#report-font");
  const button = panel.querySelector("#upload-font");
  const input = panel.querySelector("#font-file");
  const note = panel.querySelector("#font-note");
  const builtin = ["", "霞鹜 975 圆体 · 内置"];
  picker.set([], "", "正在读取字体…", true);
  picker.onchange = () => select(picker.value);
  library ??= bridge.apiGet("fonts").catch((err) => {
    library = null;
    throw err;
  });
  library
    .then(({ fonts }) => {
      if (!picker.isConnected) return;
      const entries = [builtin, ...fonts];
      picker.set(entries, current, "字体不可用 · 已回退到内置字体");
      if (current && !fonts.some(([key]) => key === current)) {
        note.textContent = "找不到所选字体，请重新上传或选择其他字体。";
      }
    })
    .catch(() => {
      if (!picker.isConnected) return;
      picker.set([builtin], current, "无法读取字体列表");
      note.textContent = "读取失败，请重新打开此页或上传字体。";
    });
  button.onclick = () => input.click();
  input.onchange = async () => {
    const file = input.files[0];
    if (!file) return;
    input.value = "";
    button.disabled = true;
    picker.inert = true;
    note.textContent = "正在上传并校验字体…";
    try {
      if (!/\.(ttf|otf|ttc)$/i.test(file.name))
        throw new Error("请选择 TTF、OTF 或 TTC 字体文件。");
      if (file.size > 32 * 1024 * 1024)
        throw new Error("单个字体不能超过 32 MiB。");
      const result = await bridge.upload("fonts", file);
      library = Promise.resolve(result);
      if (picker.isConnected) select(result.selected);
    } catch (err) {
      note.textContent = err.message || "上传失败，请检查文件格式和大小。";
    } finally {
      button.disabled = false;
      picker.inert = false;
    }
  };
}

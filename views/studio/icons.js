const paths = {
  weather: [
    "#d17a24",
    "M5 17a4 4 0 0 1 0-8 6 6 0 0 1 11 2 3 3 0 0 1 0 6H5Z M13 5a4 4 0 0 1 6 6 M17 1v1 M22 5h1 M20 3l1-1",
  ],
  news: [
    "#3875bf",
    "M6 20h13a2 2 0 0 0 2-2V4H6v14a2 2 0 0 1-4 0V9h4 M10 8h7 M10 12h7 M10 16h4",
  ],
  ai: ["#855cc5", "M10 3q1 9 8 10-7 1-8 9-1-8-8-9 7-1 8-10Z M19 2v6 M16 5h6"],
  digital: ["#267fa1", "M2 4h15v12H2z M7 20h5 M9 16v4 M14 9h8v12h-8z M17 18h2"],
  dev: ["#7855af", "M7 6l-5 6 5 6 M17 6l5 6-5 6 M14 3l-4 18"],
  tech: [
    "#507ec1",
    "M5 5h14v14H5z M9 9h6v6H9z M9 2v3 M15 2v3 M9 19v3 M15 19v3 M2 9h3 M2 15h3 M19 9h3 M19 15h3",
  ],
  steam: [
    "#36859c",
    "M7 6h10q3 0 4 7l1 5q-1 4-6-2H8q-5 6-6 2l1-5q1-7 4-7Z M8 9v5 M5.5 11.5h5 M15 12h.5 M18 10h.5",
  ],
  epic: [
    "#bd5d43",
    "M3 8h18v4H3z M5 12v9h14v-9 M12 8v13 M12 8Q4 8 6 4q3-4 6 4 3-8 6-4 2 4-6 4Z",
  ],
  games: ["#bd5991", "M12 2l9 7-9 13L3 9z M3 9h18 M12 2 8 9l4 13 4-13z"],
  finance: ["#198676", "M3 3v18h18 M7 16l5-6 3 3 6-8 M16 5h5v5"],
  sports: [
    "#c48a1a",
    "M6 3h12v6a6 6 0 0 1-12 0z M6 6H2q0 6 5 6 M18 6h4q0 6-5 6 M12 15v5 M8 21h8",
  ],
  bili: [
    "#d05482",
    "M4 6h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V8q0-2 2-2 M7 2l4 4 M17 2l-4 4 M8 11v4 M16 11v4",
  ],
  anime: [
    "#7165c0",
    "M3 5h18v15H3z M3 9h18 M8 3v4 M16 3v4 M10 12l5 2.5-5 2.5Z",
  ],
};

export function icon(key) {
  const [color, path] = paths[key];
  return `<div class="icon" style="color:${color}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg></div>`;
}

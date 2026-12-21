// Light/dark view and the screen links, shared by both screens.
// Each page sets data-theme in its <head> before drawing (no flash of the wrong view); this module switches it.
const KEY = "hmi-theme";
export const theme = () => document.documentElement.dataset.theme === "light" ? "light" : "dark";
export const cssVar = name => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

/** The plant screens. `current` is overview or trends. */
export function siteNav(current) {
  const items = [["overview", "/", "Overview"], ["trends", "/trends", "Trends"]];
  return `<nav class="site-nav" aria-label="Sections">${items.map(([k, href, label]) =>
    `<a href="${href}"${k === current ? ' aria-current="page"' : ""}>${label}</a>`).join("")}</nav>`;
}

export const themeButton = () => `<button class="btn theme-btn" id="theme-btn" type="button"></button>`;

/** Wire every theme button on the page; charts redraw through the resize event they already listen to. */
export function wireTheme() {
  const label = () => document.querySelectorAll("#theme-btn").forEach(b => {
    b.textContent = theme() === "dark" ? "☀ Light" : "☾ Dark";
    b.title = theme() === "dark" ? "Switch to the light view" : "Switch to the dark view";
  });
  document.querySelectorAll("#theme-btn").forEach(b => b.onclick = () => {
    const next = theme() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem(KEY, next); } catch (e) { /* private mode: the switch still works for this page */ }
    label();
    window.dispatchEvent(new Event("resize"));
    window.dispatchEvent(new Event("themechange"));
  });
  label();
}

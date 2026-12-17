// Runs in the Dashboard head before styles load. Bootstrap handles native controls.
(() => {
  "use strict";
  const key = "epic.dashboard.theme";
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  const modes = {auto: "adjust", light: "sun", dark: "moon"};
  let choice;
  let picker;
  try { choice = localStorage.getItem(key); } catch { /* Storage can be disabled. */ }

  function render() {
    if (!Object.prototype.hasOwnProperty.call(modes, choice)) choice = "dark";
    document.documentElement.dataset.bsTheme = choice === "auto"
      ? (system.matches ? "dark" : "light") : choice;
    if (picker) {
      picker.value = choice;
      picker.parentElement.title = "Theme · " + picker.selectedOptions[0].text;
      picker.previousElementSibling.className = "fas fa-" + modes[choice];
    }
  }

  render();
  system.addEventListener("change", render);
  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) {
      choice = event.newValue;
      render();
    }
  });
  document.addEventListener("DOMContentLoaded", () => {
    // Keep the native menu and its keyboard handlers untouched.
    const nav = document.querySelector("header .navbar #navbar");
    if (!nav || nav.querySelector(".epic-theme")) return;
    const label = document.createElement("label");
    label.className = "epic-theme";
    const icon = document.createElement("i");
    icon.setAttribute("aria-hidden", "true");
    picker = document.createElement("select");
    picker.setAttribute("aria-label", "Theme");
    picker.add(new Option("System", "auto"));
    picker.add(new Option("Light", "light"));
    picker.add(new Option("Dark", "dark"));
    label.append(icon, picker);
    nav.insertBefore(label, nav.lastElementChild);
    picker.addEventListener("change", () => {
      choice = picker.value;
      try { localStorage.setItem(key, choice); } catch { /* Use this page only. */ }
      render();
    });
    render();
  });
})();

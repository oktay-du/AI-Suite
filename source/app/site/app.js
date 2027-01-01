"use strict";
const get = id => document.getElementById(id);
const screenImage = get("screen");
function toggle(button) {
  for (const option of button.parentElement.children) {
    option.setAttribute("aria-pressed", String(option === button));
  }
}
for (const button of document.querySelectorAll("[data-lang]")) {
  button.onclick = () => {
    toggle(button);
    screenImage.src = "media/" + button.dataset.lang + ".png";
    screenImage.alt = "AI Suite overview in " + button.getAttribute("aria-label");
  };
}
const dialog = document.querySelector("dialog");
function show(title, url) {
  get("title").textContent = title;
  get("viewer").alt = title;
  get("viewer").src = url;
  dialog.showModal();
}
get("zoom").onclick = () => show(screenImage.alt, screenImage.src);
for (const button of document.querySelectorAll("[data-film]")) {
  const id = button.dataset.film;
  button.onclick = () => show(({archive:"Chat and search",languages:"Settings and languages",training:"Training setup"})[id], "media/" + id + ".gif");
}
get("close").onclick = () => dialog.close();
dialog.onclose = () => get("viewer").removeAttribute("src");
const commands = get("commands");
for (const button of document.querySelectorAll("[data-os]")) {
  button.onclick = () => {
    toggle(button);
    const win = button.dataset.os === "win";
    const setup = win ? ".\\Setup-Windows.cmd" : "./Setup-Linux.sh";
    const cli = win ? ".\\AI-Suite-CLI.exe" : "./AI-Suite";
    document.querySelector("#setup h2").textContent = win ? "Start with Windows" : "Start with Linux";
    commands.textContent = [setup + " --check", setup, cli + " --check", cli + " --cli report.daily",
      win ? ".\\AI-Suite.exe" : "./AI-Suite"].join("\n");
    get("copy").textContent = "Copy";
  };
}
document.querySelector("[data-os]").click();
get("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText(commands.textContent);
    get("copy").textContent = "Copied";
  } catch {
    window.getSelection().selectAllChildren(commands);
    get("copy").textContent = "Selected";
  }
};

// The ">" menu next to the message box (research mode, voice, models, reset).

function closeOptionsMenu() {
  optionsMenu.classList.remove("open");
  optionsBtn.setAttribute("aria-expanded", "false");
}

optionsBtn.addEventListener("click", (e) => {
  e.stopPropagation(); // otherwise the click below would close it at once
  const isOpen = optionsMenu.classList.toggle("open");
  optionsBtn.setAttribute("aria-expanded", String(isOpen));
});

// A click anywhere else closes it. A click inside does not (picking a voice
// or flipping a switch should leave it open).
document.addEventListener("click", (e) => {
  if (!optionsMenu.contains(e.target)) closeOptionsMenu();
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") closeOptionsMenu();
});

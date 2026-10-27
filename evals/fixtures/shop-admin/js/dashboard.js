(function () {
  const toggle = document.getElementById("noti-toggle");
  const layer = document.getElementById("noti-layer");
  const backdrop = document.getElementById("noti-backdrop");

  function setOpen(open) {
    layer.hidden = !open;
    backdrop.hidden = !open;
  }

  toggle.addEventListener("click", () => setOpen(layer.hidden));
  backdrop.addEventListener("click", () => setOpen(false));
})();

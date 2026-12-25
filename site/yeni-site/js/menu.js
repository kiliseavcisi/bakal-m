"use strict";
// Menü JS olmadan da açılır; bu yalnız Escape ve dışarı tıklamayla kapatır.
(() => {
  const acik = () => document.querySelectorAll("header details[open]");
  addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    acik().forEach((d) => { d.open = false; d.querySelector("summary").focus(); });
  });
  addEventListener("click", (e) => acik().forEach((d) => { if (!d.contains(e.target)) d.open = false; }));
})();

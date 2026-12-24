// Lista „Wybierz kraj” na stronie danych. Profile są w HTML; skrypt pokazuje wybrany i zapisuje kod w adresie (?kraj=JP).
// Bez JavaScriptu lista jest ukryta, a wszystkie kraje są widoczne pod sobą.
(function () {
  "use strict";
  document.documentElement.classList.add("js");

  document.addEventListener("DOMContentLoaded", function () {
    const box = document.querySelector(".wybor-kraju");
    const select = document.getElementById("wybor-kraju");
    const status = document.getElementById("kraj-status");
    const profiles = Array.from(document.querySelectorAll(".kraj"));
    const param = box.dataset.parametr;
    const fallback = profiles[0].dataset.kraj;

    function show(code) {
      const chosen = profiles.find((p) => p.dataset.kraj === code) || profiles[0];
      profiles.forEach((p) => p.classList.toggle("wybrany", p === chosen));
      select.value = chosen.dataset.kraj;
      return chosen;
    }

    function codeFromAddress() {
      const query = new URLSearchParams(location.search);
      return (query.get(param) || query.get("kraj") || query.get("country") || fallback).trim().toUpperCase();
    }

    select.addEventListener("change", function () {
      const chosen = show(select.value);
      const url = new URL(location.href);
      ["kraj", "country"].forEach((name) => url.searchParams.delete(name));
      url.searchParams.set(param, chosen.dataset.kraj);
      url.hash = "";
      history.replaceState(null, "", url);
      status.textContent = box.dataset.komunikat + chosen.dataset.nazwa;
    });

    show(codeFromAddress());
  });
})();

// Porównanie do trzech krajów. Dane są w stronie jako JSON (#porownanie-dane); treść trafia do elementów wyłącznie jako tekst.
document.addEventListener("DOMContentLoaded", function () {
  "use strict";
  const place = document.getElementById("porownanie");
  const data = JSON.parse(document.getElementById("porownanie-dane").textContent);
  const text = data.teksty;
  const make = (tag, content, className) => {
    const node = document.createElement(tag);
    if (content) node.textContent = content;
    if (className) node.className = className;
    return node;
  };

  const controls = make("fieldset", "", "porownaj");
  controls.append(make("legend", text.wybierz));
  const selects = ["PL", "SE", "JP"].map((initial, index) => {
    const label = make("label", text.kraj + " " + (index + 1));
    const select = make("select");
    select.autocomplete = "off";
    select.add(new Option(text.brak, ""));
    Object.entries(data.kraje).forEach(([code, country]) => select.add(new Option(country.nazwa, code)));
    select.value = initial;
    label.append(select);
    controls.append(label);
    return select;
  });
  const status = make("p", "", "tylko-czytnik");
  status.setAttribute("role", "status");
  const result = make("div");
  place.append(controls, status, result);

  function chart(countries) {
    const figure = make("figure", "", "wykres");
    figure.append(make("figcaption", text.wykres));
    const list = make("ul", "", "slupki");
    const maximum = Math.max(...countries.map((c) => c.tfr));
    countries.forEach((country) => {
      const row = make("li");
      const track = make("span", "", "tor");
      const bar = make("span", "", "slupek");
      track.setAttribute("aria-hidden", "true");
      bar.style.width = (100 * country.tfr) / maximum + "%";
      track.append(bar);
      row.append(make("span", country.nazwa), track, make("strong", country.wartosci[0][0]));
      list.append(row);
    });
    figure.append(list);
    return figure;
  }

  function cell(value) {
    if (!value) return make("td", "—");
    const td = make("td");
    const small = make("small", value[1] + " · ");
    const link = make("a", value[2]);
    if (/^https?:\/\//.test(value[3])) link.href = value[3];
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    small.append(link);
    td.append(make("strong", value[0]), small);
    return td;
  }

  function table(countries) {
    const wrapper = make("div", "", "tabela");
    wrapper.tabIndex = 0;
    wrapper.setAttribute("role", "region");
    wrapper.setAttribute("aria-label", text.tabela);
    const grid = make("table");
    const head = grid.createTHead().insertRow();
    [text.wskaznik, ...countries.map((c) => c.nazwa)].forEach((name) => {
      const th = make("th", name);
      th.scope = "col";
      head.append(th);
    });
    const body = grid.createTBody();
    data.wskazniki.forEach((name, index) => {
      const row = body.insertRow();
      const th = make("th", name);
      th.scope = "row";
      row.append(th, ...countries.map((c) => cell(c.wartosci[index])));
    });
    wrapper.append(grid);
    return wrapper;
  }

  function render(announce) {
    const codes = selects.map((s) => s.value).filter(Boolean);
    selects.forEach((select) => Array.from(select.options).forEach((option) => {
      option.disabled = option.value !== "" && option.value !== select.value && codes.includes(option.value);
    }));
    const countries = codes.map((code) => data.kraje[code]);
    if (countries.length < 2) result.replaceChildren(make("p", text.malo));
    else result.replaceChildren(chart(countries), table(countries), make("p", text.uwaga, "uwaga"));
    if (announce) status.textContent = countries.length < 2 ? text.malo : text.tabela + ": " + countries.map((c) => c.nazwa).join(", ");
  }

  selects.forEach((select) => select.addEventListener("change", () => render(true)));
  render(false);
});

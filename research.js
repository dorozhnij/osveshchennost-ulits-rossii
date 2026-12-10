(() => {
  const input = document.getElementById("settlement-query");
  const suggestions = document.getElementById("settlement-suggestions");
  const status = document.getElementById("settlement-search-status");
  const result = document.getElementById("settlement-result");
  if (!input || !suggestions || !status || !result) return;

  const decimal = new Intl.NumberFormat("ru-RU", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 2,
  });
  let rows = [];

  const showResult = (row) => {
    input.value = row.name;
    suggestions.replaceChildren();
    result.replaceChildren();
    const place = document.createElement("p");
    place.className = "settlement-search__place";
    place.textContent = `${row.name}, ${row.region}`;
    const value = document.createElement("p");
    value.className = "settlement-search__value";
    value.textContent = `${decimal.format(row.light_pct)}%`;
    const detail = document.createElement("p");
    detail.className = "settlement-search__detail";
    detail.textContent = `Освещено ${decimal.format(row.lit_km)} из ${decimal.format(row.total_km)} км улиц`;
    result.append(place, value, detail);
    result.hidden = false;
    status.textContent = "Показатель найден в массиве исследования";
  };

  const render = () => {
    const query = input.value.trim().toLocaleLowerCase("ru-RU");
    suggestions.replaceChildren();
    result.hidden = true;
    if (query.length < 2) {
      status.textContent = "Введите минимум две буквы";
      return;
    }
    const matches = rows
      .filter((row) => `${row.name} ${row.region}`.toLocaleLowerCase("ru-RU").includes(query))
      .sort((left, right) => {
        const leftName = left.name.toLocaleLowerCase("ru-RU");
        const rightName = right.name.toLocaleLowerCase("ru-RU");
        const rank = (name) => name === query ? 0 : (name.startsWith(query) ? 1 : 2);
        return rank(leftName) - rank(rightName) || right.pop - left.pop || leftName.localeCompare(rightName, "ru-RU");
      })
      .slice(0, 8);
    status.textContent = matches.length ? `Найдено вариантов: ${matches.length}` : "Совпадений нет";
    matches.forEach((row) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      const name = document.createElement("span");
      name.textContent = row.name;
      const region = document.createElement("small");
      region.textContent = row.region;
      button.append(name, region);
      button.addEventListener("click", () => showResult(row));
      item.append(button);
      suggestions.append(item);
    });
  };

  fetch("data/search.json")
    .then((response) => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    })
    .then((data) => {
      rows = data;
      status.textContent = `Поиск по ${new Intl.NumberFormat("ru-RU").format(rows.length)} населённым пунктам`;
      input.addEventListener("input", render);
    })
    .catch(() => {
      status.textContent = "Поиск не загрузился. Откройте страницу через локальный сервер.";
      input.disabled = true;
    });
})();

(() => {
  const form = document.getElementById("hero-settlement-search");
  const input = document.getElementById("hero-settlement-query");
  const suggestions = document.getElementById("hero-settlement-suggestions");
  const status = document.getElementById("hero-settlement-status");
  if (!form || !input || !suggestions || !status) return;

  let rows = [];
  let timer;
  let placeholderTimer;
  let placeholderRunning = false;
  const percent = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 2 });
  const normalize = (value) => value.toLocaleLowerCase("ru-RU").replace(/^\S+\s+/, "");

  const closeSuggestions = () => {
    suggestions.replaceChildren();
    suggestions.hidden = true;
  };

  const setStatus = (message = "") => {
    status.textContent = message;
    status.hidden = !message;
  };

  const stopPlaceholderAnimation = () => {
    placeholderRunning = false;
    window.clearTimeout(placeholderTimer);
  };

  const startPlaceholderAnimation = () => {
    if (placeholderRunning || !rows.length || input.value) return;
    placeholderRunning = true;
    const reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const nextName = () => rows[Math.floor(Math.random() * rows.length)].name;
    if (reduceMotion) {
      input.placeholder = nextName();
      return;
    }

    const typeName = () => {
      if (!placeholderRunning || input.value) return;
      const sample = nextName();
      let position = 0;
      const typeLetter = () => {
        if (!placeholderRunning || input.value) return;
        input.placeholder = sample.slice(0, position);
        position += 1;
        if (position <= sample.length) {
          placeholderTimer = window.setTimeout(typeLetter, 65);
        } else {
          placeholderTimer = window.setTimeout(typeName, 1700);
        }
      };
      typeLetter();
    };
    typeName();
  };

  const selectRow = (row) => {
    input.value = row.name;
    closeSuggestions();
    setStatus(`${row.name}, ${row.region} — освещено ${percent.format(row.light_pct)}% улиц`);
    const map = window.llmaps_map;
    if (map && row.coordinates) {
      if (typeof map.stop === "function") map.stop();
      // Keep the selected point in the visual gap below the search field and
      // above the research link instead of placing it under the hero copy.
      const verticalOffset = Math.min(120, Math.max(56, window.innerHeight * 0.1));
      map.flyTo({
        center: row.coordinates,
        zoom: 8,
        offset: [0, verticalOffset],
        duration: 1700,
        essential: true,
      });
    }
  };

  const render = () => {
    const query = input.value.trim().toLocaleLowerCase("ru-RU");
    if (query.length < 2) {
      closeSuggestions();
      setStatus();
      return;
    }

    const matches = rows
      .filter((row) => `${row.name} ${row.region}`.toLocaleLowerCase("ru-RU").includes(query))
      .sort((left, right) => {
        const leftName = normalize(left.name);
        const rightName = normalize(right.name);
        const rank = (name) => name === query ? 0 : (name.startsWith(query) ? 1 : 2);
        return rank(leftName) - rank(rightName) || right.pop - left.pop || leftName.localeCompare(rightName, "ru-RU");
      })
      .slice(0, 7);

    suggestions.replaceChildren();
    matches.forEach((row) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.innerHTML = `<span>${row.name}</span><small>${row.region}</small>`;
      button.addEventListener("click", () => selectRow(row));
      item.appendChild(button);
      suggestions.appendChild(item);
    });
    suggestions.hidden = false;
    setStatus(matches.length ? "" : "Совпадений нет");
  };

  Promise.all([
    fetch("data/search.json").then((response) => response.json()),
    fetch("data/search-coordinates.json").then((response) => response.json())
  ]).then(([data, coordinates]) => {
    rows = data.map((row, index) => ({ ...row, coordinates: coordinates[index] }));
    setStatus();
    input.disabled = false;
    startPlaceholderAnimation();
  }).catch(() => {
    setStatus("Поиск не загрузился");
  });

  input.addEventListener("input", () => {
    if (input.value) stopPlaceholderAnimation();
    else startPlaceholderAnimation();
    window.clearTimeout(timer);
    timer = window.setTimeout(render, 120);
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closeSuggestions();
    if (event.key === "Enter") {
      event.preventDefault();
      suggestions.querySelector("button")?.click();
    }
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    suggestions.querySelector("button")?.click();
  });
  document.addEventListener("click", (event) => {
    if (!form.contains(event.target)) closeSuggestions();
  });
})();

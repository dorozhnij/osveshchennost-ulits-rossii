(() => {
  const canvas = document.querySelector(".research-canvas");
  if (canvas) {
    const resizeCanvas = () => {
      try {
        const documentElement = canvas.contentDocument?.documentElement;
        if (documentElement) canvas.style.height = `${documentElement.scrollHeight}px`;
      } catch (error) {
        console.warn("Research canvas height could not be measured", error);
      }
    };
    canvas.addEventListener("load", resizeCanvas);
    window.addEventListener("resize", resizeCanvas);

    document.querySelectorAll("[data-iframe-target]").forEach((link) => {
      link.addEventListener("click", (event) => {
        const target = canvas.contentDocument?.getElementById(link.dataset.iframeTarget);
        if (!target) return;
        event.preventDefault();
        const top = canvas.getBoundingClientRect().top + window.scrollY + target.getBoundingClientRect().top;
        window.scrollTo({ top, behavior: "smooth" });
      });
    });
  }

  const initRanking = async () => {
    const body = document.getElementById("ranking-body");
    const status = document.getElementById("ranking-status");
    const population = document.getElementById("population-filter");
    const search = document.getElementById("ranking-search");
    const more = document.getElementById("ranking-more");
    if (!body || !status || !population || !search || !more) return;

    const number = new Intl.NumberFormat("ru-RU");
    const decimal = new Intl.NumberFormat("ru-RU", {
      minimumFractionDigits: 1,
      maximumFractionDigits: 2,
    });
    const state = {
      rows: [],
      sort: "light_pct",
      direction: "desc",
      shown: 25,
      query: "",
    };

    const cell = (value, className, label) => {
      const td = document.createElement("td");
      if (className) td.className = className;
      if (label) td.dataset.label = label;
      td.textContent = value;
      return td;
    };

    const updateSortHeaders = () => {
      document.querySelectorAll("th[aria-sort]").forEach((th) => th.removeAttribute("aria-sort"));
      const button = document.querySelector(`[data-sort="${state.sort}"]`);
      if (button) {
        button.closest("th").setAttribute(
          "aria-sort",
          state.direction === "asc" ? "ascending" : "descending",
        );
      }
    };

    const currentRows = () => {
      const minPop = Number(population.value);
      const query = state.query.trim().toLocaleLowerCase("ru-RU");
      const rows = state.rows.filter((row) => {
        if (row.pop < minPop) return false;
        if (!query) return true;
        return `${row.name} ${row.region}`.toLocaleLowerCase("ru-RU").includes(query);
      });
      const factor = state.direction === "asc" ? 1 : -1;
      rows.sort((a, b) => {
        const left = a[state.sort];
        const right = b[state.sort];
        let result;
        if (typeof left === "string") {
          result = left.localeCompare(right, "ru-RU");
        } else {
          result = left - right;
        }
        if (result === 0 && state.sort !== "pop") result = b.pop - a.pop;
        if (result === 0) result = a.name.localeCompare(b.name, "ru-RU");
        return result * factor;
      });
      return rows;
    };

    const render = () => {
      const rows = currentRows();
      body.replaceChildren();
      rows.slice(0, state.shown).forEach((row, index) => {
        const tr = document.createElement("tr");
        tr.append(cell(number.format(index + 1), "num", "Место"));
        tr.append(cell(row.name, "place-name", "Населённый пункт"));
        tr.append(cell(row.region, "", "Регион"));
        tr.append(cell(number.format(row.pop), "num", "Население"));

        const lightCell = document.createElement("td");
        lightCell.className = "num";
        lightCell.dataset.label = "Освещённость";
        const light = document.createElement("span");
        light.className = `light-value${row.light_pct >= 90 ? " is-high" : ""}`;
        light.textContent = `${decimal.format(row.light_pct)}%`;
        lightCell.append(light);
        tr.append(lightCell);

        tr.append(cell(decimal.format(row.total_km), "num", "Улицы, км"));
        body.append(tr);
      });

      status.textContent = `Найдено: ${number.format(rows.length)}. Показано: ${number.format(Math.min(rows.length, state.shown))}.`;
      more.hidden = state.shown >= rows.length;
      updateSortHeaders();
    };

    try {
      const response = await fetch("data/ranking.json");
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      state.rows = await response.json();
      render();
    } catch (error) {
      status.textContent = "Рейтинг не загрузился. Запустите страницу через локальный HTTP-сервер и пересоберите build_map.py.";
      console.error("Ranking data failed to load", error);
      return;
    }

    document.querySelectorAll("[data-sort]").forEach((button) => {
      button.addEventListener("click", () => {
        const key = button.dataset.sort;
        if (state.sort === key) {
          state.direction = state.direction === "asc" ? "desc" : "asc";
        } else {
          state.sort = key;
          state.direction = key === "name" || key === "region" ? "asc" : "desc";
        }
        state.shown = 25;
        render();
      });
    });

    population.addEventListener("change", () => {
      state.shown = 25;
      render();
    });

    let searchTimer;
    search.addEventListener("input", () => {
      window.clearTimeout(searchTimer);
      searchTimer = window.setTimeout(() => {
        state.query = search.value;
        state.shown = 25;
        render();
      }, 250);
    });

    more.addEventListener("click", () => {
      state.shown += 25;
      render();
    });
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initRanking, { once: true });
  } else {
    initRanking();
  }
})();

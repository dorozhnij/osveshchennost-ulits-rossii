# Освещённость улиц — населённые пункты России

Лендинг с интерактивным исследованием, аналитическими выводами и сортируемым рейтингом населённых пунктов. Первый экран занимает гибридная карта:

- **Глобус** — проекция MapLibre с атмосферным ободом; границы стран и регионов на подложке скрыты, остальные слои OpenFreeMap сохранены.
- **Обзор (zoom &lt; 7.2)** — круги в MapLibre (GPU) из **векторных тайлов**, цвет и размер по освещённости и населению; LOD по численности при отдалении.
- **Деталь (zoom ≥ 7.2)** — **кольца на canvas**: площадь ~ население, дуга ~ % освещённости; данные с видимых векторных тайлов (`queryRenderedFeatures`).

Населённые пункты появляются по мере приближения: от 100 тыс. жителей на обзоре страны, от 20 тыс. на zoom 4.5, от 5 тыс. на zoom 7.8, от 1 тыс. на zoom 8.8. Посёлки менее 500 жителей показываются с zoom 11, все точки — только с zoom 12.5. Пороги общие для GPU-кругов, canvas-колец и кликабельных областей.

## Сборка

```bash
pip install llmaps pandas matplotlib
# brew install tippecanoe pmtiles

python prepare_data.py      # data/points.geojson
python build_tiles.py       # data/tiles/, data/tiles.json, settlements.pmtiles
python build_map.py         # index.html + компактный data/ranking.json
python build_static_preview.py   # preview_russia.png (опционально)

python -m http.server 8766
# http://127.0.0.1:8766/
```

**Локально** для быстрой разработки без пересборки тайлов: `python build_map.py --geojson` (точки из `data/points.geojson`, кольца + GPU-круги).

Для **продакшена** — `build_tiles.py`, затем `build_map.py` (XYZ/PBF, работает и с `python -m http.server`). Если хостинг поддерживает HTTP byte ranges, можно собрать однофайловый вариант: `python build_map.py --pmtiles`.

`data/ranking.json` содержит только населённые пункты от 10 тысяч жителей и нужен для таблицы на лендинге. По умолчанию рейтинг показывает города от 100 тысяч; порог, поиск и сортировка работают в браузере. Полный GeoJSON в `index.html` не встраивается.

Справка: `python -m http.server` отдаёт `.pbf` как `application/octet-stream` — для gzip-тайлов нужен сервер с `Content-Encoding: gzip` или пересборка с `--no-tile-compression` (у нас уже так).

## Данные

| Источник | Роль |
|----------|------|
| `освещенность_улиц_с_координатами.csv` | ОКТМО, протяжённость улиц, доля освещённости |
| `RussianOikonymsDataset` | Координаты и население (атрибуция Яндекса) |

В GeoJSON / тайлы попадают только НП с координатами и указанным % освещённости (~62 тыс.).

## Инструменты

- [Tippecanoe](https://github.com/felt/tippecanoe) — векторные тайлы из точек
- [PMTiles](https://github.com/protomaps/go-pmtiles) — один файл тайлов для статики
- [LLMaps](https://github.com/greadr71/LLMaps) / MapLibre — карта и попапы

import { readFile, writeFile } from "node:fs/promises";

const sourcePath = new URL("../data/points.geojson", import.meta.url);
const outputPath = new URL("../data/search-coordinates.json", import.meta.url);
const source = JSON.parse(await readFile(sourcePath, "utf8"));
const coordinates = source.features.map((feature) => feature.geometry.coordinates);
await writeFile(outputPath, JSON.stringify(coordinates));
console.log(`Записано координат: ${coordinates.length}`);

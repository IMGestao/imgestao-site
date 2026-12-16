import {readFileSync} from "node:fs";
import {validateMarket} from "../src/features/observatorio/marketMetrics.js";

const snapshot = JSON.parse(readFileSync(
  new URL("../src/features/observatorio/market-edition.json", import.meta.url),
  "utf8",
));

if (!validateMarket(snapshot)) {
  const empty = values => Array.isArray(values) && values.length === 0;
  if (snapshot.status !== "pending" || !empty(snapshot.rows) || !empty(snapshot.references)) {
    throw new Error("A edição de mercado pendente deve conter apenas o catálogo e deixar as contagens e referências vazias.");
  }
}

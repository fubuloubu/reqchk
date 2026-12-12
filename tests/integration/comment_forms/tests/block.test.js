// @req vgyxz5
import { load } from "../src/block.js";

export function testLoad() {
  return load() === "widget";
}

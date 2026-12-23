// Exercise the packaged sharp bridge with an externally supplied library.
// Run in a disposable Linux container with LD_LIBRARY_PATH=/replacement.
import { strict as assert } from "node:assert";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const candidate = "/replacement/libvips-cpp.so.8.18.8";
const sharp = createRequire("/srv/web/package.json")("sharp");
const png = await sharp({
  create: { width: 1, height: 1, channels: 3, background: "#336699" },
}).png().toBuffer();
assert.equal(png.subarray(0, 8).toString("hex"), "89504e470d0a1a0a");
assert.deepEqual(await sharp(png).raw().toBuffer(), Buffer.from([51, 102, 153]));

// A successful encode alone could have used the original library.
const libraries = readFileSync("/proc/self/maps", "utf8")
  .split("\n")
  .filter((line) => line.includes("/libvips-cpp.so."))
  .map((line) => line.trim().split(/\s+/).at(-1));
assert.deepEqual([...new Set(libraries)], [candidate], "Unexpected libvips path");
console.log("sharp loaded " + candidate + " and passed the 1x1 PNG round trip.");

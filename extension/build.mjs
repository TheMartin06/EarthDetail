import { build } from "esbuild";

const common = {
  bundle: true,
  target: "es2022",
  sourcemap: false,
  minify: false
};

await Promise.all([
  build({
    ...common,
    entryPoints: ["src/service-worker.ts"],
    outfile: "dist/service-worker.js",
    format: "esm"
  }),
  build({
    ...common,
    entryPoints: ["src/bridge-content-script.ts"],
    outfile: "dist/bridge-content-script.js",
    format: "iife"
  }),
  build({
    ...common,
    entryPoints: ["src/editor-content-script.ts"],
    outfile: "dist/editor-content-script.js",
    format: "iife"
  }),
  build({
    ...common,
    entryPoints: ["src/popup.ts"],
    outfile: "dist/popup.js",
    format: "esm"
  })
]);

console.log("EarthDetail MV3 extension built into extension/dist/");

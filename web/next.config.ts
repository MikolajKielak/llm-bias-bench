import path from "node:path";
import type { NextConfig } from "next";

// A static export served by GitHub Pages under /<repository name>/.
const config: NextConfig = {
  output: "export",
  basePath: "/llm-bias-bench",
  trailingSlash: true,
  turbopack: { root: path.resolve(".") },
};

export default config;

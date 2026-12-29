import { copyFileSync } from "node:fs";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

const api = { "/api": "http://127.0.0.1:8600" };

/** Static hosts answer an unknown address with 404.html; here that is the site itself, which has its own "not found" page. */
const notFoundPage: Plugin = { name: "not-found-page", closeBundle: () => copyFileSync("dist/index.html", "dist/404.html") };

export default defineConfig({
  plugins: [react(), notFoundPage],
  server: { proxy: api },
  preview: { proxy: api },
});

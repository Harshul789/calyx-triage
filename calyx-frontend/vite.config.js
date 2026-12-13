import { defineConfig } from "vite";

const proxy = {
  "/api": process.env.CALYX_API_ORIGIN || "http://127.0.0.1:8201",
};

export default defineConfig({ server: { proxy }, preview: { proxy } });

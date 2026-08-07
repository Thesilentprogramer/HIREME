import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
    },
  },
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
  clearScreen: false,
  server: {
    port: 1420,
    strictPort: true,
    // Match sidecar on IPv4; localhost-only bind avoids Safari [::1] vs 127.0.0.1 mismatches
    host: "127.0.0.1",
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8472",
        changeOrigin: true,
      },
      "/oauth": {
        target: "http://127.0.0.1:8472",
        changeOrigin: true,
      },
    },
  },
  envPrefix: ["VITE_", "TAURI_"],
  build: {
    target: "esnext",
    minify: !process.env.TAURI_DEBUG ? "esbuild" : false,
    sourcemap: !!process.env.TAURI_DEBUG,
  },
});

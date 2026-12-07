import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  clearScreen: false,
  server: {
    port: 1420,
    strictPort: true,
    // Rust artifacts lock files while compiling; watching them crashes dev with EBUSY.
    watch: {
      ignored: ["**/src-tauri/**"],
    },
  },
});
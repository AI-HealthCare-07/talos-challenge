import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 개발 중에는 /api를 FastAPI(8000)로 넘긴다. 배포에서는 Nginx가 같은 일을 한다.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": "http://localhost:8000" } },
  build: { outDir: "dist", sourcemap: false },
});

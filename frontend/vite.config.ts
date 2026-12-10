import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// The GoalMind FastAPI backend has no CORS headers, so in development the browser
// calls /api on this server and Vite forwards it to the backend.
const BACKEND = process.env.GOALMIND_BACKEND ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { "/api": BACKEND, "/health": BACKEND } },
  preview: { proxy: { "/api": BACKEND, "/health": BACKEND } },
});

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath, URL } from "node:url";
import devMock from "./scripts/devMock";

const apiTarget = process.env.VITE_API_PROXY_TARGET || "http://127.0.0.1:5000";
// Compte fictif en développement local uniquement (voir scripts/devMock.ts).
const mockAccount = process.env.VITE_MOCK_ACCOUNT;

export default defineConfig({
  plugins: [react(), tailwindcss(), ...(mockAccount ? [devMock(mockAccount)] : [])],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    host: "127.0.0.1",
    port: Number(process.env.VITE_PORT) || 5173,
    proxy: {
      "/api": {
        target: apiTarget,
        changeOrigin: true,
      },
      "/socket.io": {
        target: apiTarget,
        changeOrigin: true,
        ws: true,
        // Le serveur de jeu n'accepte que les origines de CORS_ORIGINS. Pour essayer le jeu
        // en ligne en local sur un autre port, lancer l'API avec ALLOW_LOCAL_CORS=1, ou
        // donner ici une origine acceptée : VITE_DEV_SOCKET_ORIGIN=https://… npm run dev
        configure: (proxy) => {
          const origin = process.env.VITE_DEV_SOCKET_ORIGIN;
          if (!origin) return;
          proxy.on("proxyReq", (req) => {
            if (req.getHeader("origin")) req.setHeader("origin", origin);
          });
        },
      },
    },
  },
  build: {
    outDir: "../4mation_dashboard_deploy",
    emptyOutDir: true,
  },
});

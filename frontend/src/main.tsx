import { StrictMode } from "react";
// The --stapel-* custom properties every cssVar() reads (npm run gen:tokens).
import "./stapel-tokens/tokens.css";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";
import { router } from "./routes.js";
import { ModulesProvider } from "./modules.js";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ModulesProvider>
      <RouterProvider router={router} />
    </ModulesProvider>
  </StrictMode>
);

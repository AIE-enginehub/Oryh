import { StrictMode, Suspense, lazy } from "react";
import { createRoot, type Root } from "react-dom/client";

import "./entry.css";
import { OryhLogo } from "./components/OryhLogo";
import { consoleLoadingMessage } from "./i18n";

// Console-only entry. The public website is its own project and container
// (../site); nothing here loads marketing code.
const ConsoleRoot = lazy(() => import("./ConsoleRoot"));

declare global {
  interface Window {
    __oryhReactRoot?: Root;
  }
}

const root = window.__oryhReactRoot ?? createRoot(document.getElementById("root")!);
window.__oryhReactRoot = root;

const loading = consoleLoadingMessage();
document.documentElement.lang = loading.language;
document.title = "ORYH Console";
root.render(
  <StrictMode>
    <Suspense
      fallback={(
        <main className="console-entry-loading" aria-busy="true" aria-label={loading.label}>
          <OryhLogo />
          <p>{loading.label}</p>
        </main>
      )}
    >
      <ConsoleRoot />
    </Suspense>
  </StrictMode>,
);

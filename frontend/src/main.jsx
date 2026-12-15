/**
 * ENTRY POINT (MAIN)
 * Description: Mounts the root React application inside StrictMode with router and authentication context providers.
 * Responsibility: Initializes the DOM root container, composes global providers (`BrowserRouter`, `AuthProvider`), imports global styles, and renders `App`.
 * Independence: Application entry point depending on React DOM client, routing/auth providers, global stylesheet imports, and `App`.
 */

//#region Import

// React
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

// Routing
import { BrowserRouter } from "react-router-dom";

// Context
import { AuthProvider } from "./context/AuthContext.jsx";

// App
import App from "./App.jsx";

// Styles
import "./styles/index.css";

//#endregion

//#region Mount

/**
 * Mount the root application into the `#root` DOM element.
 */
createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
);

//#endregion
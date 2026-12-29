import "@fontsource/bowlby-one/latin-400.css";
import "@fontsource-variable/dm-sans/index.css";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";
import "./pages.css";

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);

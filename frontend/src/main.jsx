// src/main.jsx
//
// Application entry point. Mounts the React tree into #root (see index.html)
// and wraps everything in BrowserRouter so pages can use react-router-dom.

import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App.jsx";
import "./styles/index.css";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>
);

import "@fontsource-variable/inter";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router-dom";
import { ApiError } from "./api/client";
import { AuthProvider } from "./app/auth";
import { createRouter } from "./app/router";
import { Toaster, TooltipProvider } from "./ui";
import "./index.css";

// A refused or invalid request will not succeed on a second try; a dropped connection or a busy server might.
const retryable = (count: number, error: unknown) => count < 2 && error instanceof ApiError && (error.kind !== "http" || error.status >= 502);
const client = new QueryClient({ defaultOptions: { queries: { retry: retryable, refetchOnWindowFocus: false, staleTime: 15_000 } } });

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={client}>
      <AuthProvider>
        <TooltipProvider>
          <RouterProvider router={createRouter()} />
          <Toaster />
        </TooltipProvider>
      </AuthProvider>
    </QueryClientProvider>
  </StrictMode>,
);

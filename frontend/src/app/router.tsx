import { lazy, Suspense, type ReactNode } from "react";
import { createBrowserRouter, createMemoryRouter, type RouteObject } from "react-router-dom";
import LandingPage from "../pages/landing/LandingPage";
import LoginPage from "../pages/LoginPage";
import MatchPage from "../pages/MatchPage";
import NotFound, { RouteError } from "../pages/NotFound";
import { Skeleton } from "../ui";
import AppShell from "./AppShell";
import { RequireAuth } from "./auth";

// The heavier screens (charts, the chat, the review desk) load when first opened, so the landing page and the first screen stay light.
const ReviewPage = lazy(() => import("../pages/ReviewPage"));
const EntityPage = lazy(() => import("../pages/EntityPage"));
const AssistantPage = lazy(() => import("../pages/AssistantPage"));
const MetricsPage = lazy(() => import("../pages/MetricsPage"));

function PageSkeleton() {
  return (
    <div className="space-y-4" role="status" aria-label="Loading the page">
      <Skeleton className="h-8 w-64" />
      <Skeleton className="h-4 w-96 max-w-full" />
      <Skeleton className="h-64 w-full" />
    </div>
  );
}
const lazyPage = (node: ReactNode) => <Suspense fallback={<PageSkeleton />}>{node}</Suspense>;

export const routes: RouteObject[] = [
  { path: "/", element: <LandingPage />, errorElement: <RouteError /> },
  { path: "/login", element: <LoginPage />, errorElement: <RouteError /> },
  {
    path: "/app",
    element: <RequireAuth />,
    errorElement: <RouteError />,
    children: [
      {
        element: <AppShell />,
        children: [
          { index: true, element: <MatchPage /> },
          { path: "review", element: lazyPage(<ReviewPage />) },
          { path: "entities", element: lazyPage(<EntityPage />) },
          { path: "entities/:entityId", element: lazyPage(<EntityPage />) },
          { path: "assistant", element: lazyPage(<AssistantPage />) },
          { path: "metrics", element: lazyPage(<MetricsPage />) },
        ],
      },
    ],
  },
  { path: "*", element: <NotFound /> },
];

export const createRouter = () => createBrowserRouter(routes);
export const createTestRouter = (path: string) => createMemoryRouter(routes, { initialEntries: [path] });

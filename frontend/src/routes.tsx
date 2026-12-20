import { createBrowserRouter } from "react-router";

import { Layout } from "./components/Layout";
import { GuestOnly, RequireAuth } from "./components/Routes";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";

export const routes = [
  {
    element: <Layout />,
    children: [
      {
        element: <GuestOnly />,
        children: [
          { path: "/login", element: <LoginPage /> },
          { path: "/register", element: <RegisterPage /> },
        ],
      },
      { element: <RequireAuth />, children: [{ path: "/", element: <HomePage /> }] },
      { path: "*", element: <NotFound /> },
    ],
  },
];

function NotFound() {
  return (
    <main className="py-16 text-center">
      <h1 className="text-2xl font-bold">Page not found</h1>
      <a href="/" className="mt-4 inline-block text-teal-700 underline">
        Go home
      </a>
    </main>
  );
}

export const router = () => createBrowserRouter(routes);

import { createBrowserRouter } from "react-router";

import { Layout } from "./components/Layout";
import { GuestOnly, RequireAuth } from "./components/Routes";
import { HomePage } from "./pages/HomePage";
import { InvitePage } from "./pages/InvitePage";
import { JoinPage } from "./pages/JoinPage";
import { LoginPage } from "./pages/LoginPage";
import { NewTaskPage } from "./pages/NewTaskPage";
import { RegisterPage } from "./pages/RegisterPage";
import { RoomPage } from "./pages/RoomPage";
import { TaskPage } from "./pages/TaskPage";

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
      {
        element: <RequireAuth />,
        children: [
          { path: "/", element: <HomePage /> },
          { path: "/join/:token", element: <JoinPage /> },
          { path: "/rooms/:roomId", element: <RoomPage /> },
          { path: "/rooms/:roomId/invite", element: <InvitePage /> },
          { path: "/rooms/:roomId/new", element: <NewTaskPage /> },
          { path: "/tasks/:taskId", element: <TaskPage /> },
        ],
      },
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

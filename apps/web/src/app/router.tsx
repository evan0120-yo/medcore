import { createBrowserRouter } from "react-router-dom";

import { AppShell } from "@/components/layout/AppShell";
import { SystemStatusPage } from "@/features/system/pages/SystemStatusPage";

export const appRouter = createBrowserRouter([
  {
    path: "/",
    element: <AppShell />,
    children: [
      {
        index: true,
        element: <SystemStatusPage />,
      },
    ],
  },
]);

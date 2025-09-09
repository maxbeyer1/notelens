import { createRootRoute, Outlet } from "@tanstack/react-router";
import { TanStackRouterDevtools } from "@tanstack/router-devtools";
import { AnimatePresence } from "framer-motion";
import { useEffect } from "react";
import { backendService } from "@/lib/backend";

export const Route = createRootRoute({
  component: () => {
    useEffect(() => {
      // Start the backend when the app loads
      backendService.startBackend().catch((error) => {
        console.error(
          "Failed to start backend during app initialization:",
          error
        );
      });
    }, []);

    return (
      <>
        <AnimatePresence mode="wait">
          <Outlet />
        </AnimatePresence>
        {process.env.NODE_ENV === "development" && <TanStackRouterDevtools />}
      </>
    );
  },
});

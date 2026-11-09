import { Navigate, Outlet, useLocation } from "react-router-dom";

import { AppLoading } from "@/components/AppLoading";
import { AppShell } from "@/components/AppShell";
import { AppDataProvider } from "@/context/AppDataContext";
import { useAuth } from "@/context/AuthContext";

export function ProtectedLayout() {
  const { user, initializing } = useAuth();
  const location = useLocation();

  if (initializing) return <AppLoading />;

  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: `${location.pathname}${location.search}` }}
      />
    );
  }

  return (
    <AppDataProvider>
      <AppShell>
        <Outlet />
      </AppShell>
    </AppDataProvider>
  );
}

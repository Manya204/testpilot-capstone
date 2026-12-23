import { useEffect } from "react";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { Loading } from "./components/Feedback";
import { Layout } from "./components/Layout";
import { useRoute } from "./lib/hooks";
import { NAV_ITEMS } from "./nav";
import { AccountPage } from "./pages/AccountPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DefectsPage } from "./pages/DefectsPage";
import { ExecutionsPage } from "./pages/ExecutionsPage";
import { LoginPage } from "./pages/LoginPage";
import { ReportsPage } from "./pages/ReportsPage";
import { RequirementsPage } from "./pages/RequirementsPage";
import { TestCasesPage } from "./pages/TestCasesPage";
import { UsersPage } from "./pages/UsersPage";

const PAGES: Record<string, () => JSX.Element> = {
  "/": DashboardPage,
  "/requirements": RequirementsPage,
  "/test-cases": TestCasesPage,
  "/executions": ExecutionsPage,
  "/defects": DefectsPage,
  "/reports": ReportsPage,
  "/users": UsersPage,
  "/account": AccountPage,
};

function NotFound() {
  return (
    <section>
      <h1>Page not found</h1>
      <p>
        <a href="#/">Return to the dashboard</a>
      </p>
    </section>
  );
}

function Shell() {
  const { user, loading } = useAuth();
  const route = useRoute();
  const known = NAV_ITEMS.find((n) => n.path === route);
  const title = !user ? "Sign in" : (known?.label ?? "Page not found");
  useEffect(() => {
    document.title = `${title} · TestPilot`;
  }, [title]);
  if (loading) return <Loading label="Restoring session…" />;
  if (!user) return <LoginPage />;
  const Page = known ? PAGES[route] : NotFound;
  return (
    <Layout route={route}>
      <Page />
    </Layout>
  );
}

/** Application root. */
export function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  );
}

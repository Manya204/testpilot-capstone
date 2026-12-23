import type { ReactNode } from "react";
import { useAuth } from "../auth/AuthContext";
import { NAV_ITEMS } from "../nav";

/** Application shell: skip link, header, role-aware navigation and main landmark. */
export function Layout({ route, children }: { route: string; children: ReactNode }) {
  const { user, isAdmin, logout } = useAuth();
  const items = NAV_ITEMS.filter((item) => !item.adminOnly || isAdmin);
  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <header className="topbar">
        <span className="brand">TestPilot</span>
        <div className="userbox">
          <span>
            {user?.username} ({user?.role})
          </span>
          <button type="button" className="btn" onClick={() => void logout()}>
            Sign out
          </button>
        </div>
      </header>
      <nav aria-label="Main" className="sidenav">
        <ul>
          {items.map((item) => (
            <li key={item.path}>
              <a href={`#${item.path}`} aria-current={route === item.path ? "page" : undefined}>
                {item.label}
              </a>
            </li>
          ))}
        </ul>
      </nav>
      <main id="main" tabIndex={-1} className="content">
        {children}
      </main>
    </div>
  );
}

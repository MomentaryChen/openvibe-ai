"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState, type ReactNode } from "react";

import { TopBar } from "@/components/layout/top-bar";
import { Button } from "@/components/ui/button";
import { adminApi } from "@/lib/api-client";
import { clearAdminApiKey } from "@/lib/auth";
import { labels, navGroups } from "@/lib/labels.zh";

type AdminShellProps = {
  children: ReactNode;
  pageTitle: string;
  onRefresh?: () => void;
  refreshing?: boolean;
};

export function AdminShell({
  children,
  pageTitle,
  onRefresh,
  refreshing,
}: AdminShellProps): JSX.Element {
  const pathname: string = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [backendOk, setBackendOk] = useState<boolean | null>(null);

  const checkBackend = useCallback(async (): Promise<void> => {
    try {
      await adminApi.healthCheck();
      setBackendOk(true);
    } catch {
      setBackendOk(false);
    }
  }, []);

  useEffect(() => {
    void checkBackend();
  }, [checkBackend]);

  function handleLogout(): void {
    clearAdminApiKey();
    router.push("/login");
  }

  const navContent = (
    <>
      <div className="mb-6">
        <p className="text-xs uppercase tracking-widest text-admin-muted">
          {labels.appName}
        </p>
        <h1 className="text-lg font-semibold text-white">{labels.appTitle}</h1>
      </div>
      {navGroups.map((group) => (
        <div key={group.title} className="mb-4">
          <p className="mb-1 px-3 text-xs font-medium uppercase tracking-wide text-admin-muted/80">
            {group.title}
          </p>
          <div className="flex flex-col gap-0.5">
            {group.items.map((item) => {
              const active: boolean =
                pathname === item.href ||
                (item.href !== "/" && pathname.startsWith(item.href));
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`rounded-md px-3 py-2 text-sm ${
                    active
                      ? "bg-admin-accent/20 text-admin-accent"
                      : "text-admin-muted hover:bg-white/5 hover:text-white"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>
        </div>
      ))}
      <Button variant="ghost" className="mt-4 w-full justify-start" onClick={handleLogout}>
        {labels.actions.logout}
      </Button>
    </>
  );

  return (
    <div className="min-h-screen lg:flex">
      <aside className="hidden w-60 shrink-0 border-r border-admin-border bg-admin-panel p-4 lg:block">
        {navContent}
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-black/60"
            aria-label="關閉選單"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 h-full w-72 overflow-y-auto border-r border-admin-border bg-admin-panel p-4">
            {navContent}
          </aside>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-2 border-b border-admin-border bg-admin-panel px-4 py-3 lg:hidden">
          <Button variant="secondary" onClick={() => setMobileOpen(true)}>
            選單
          </Button>
          <span className="text-sm font-medium text-white">{pageTitle}</span>
        </div>
        <main className="flex-1 p-4 sm:p-6">
          <TopBar
            title={pageTitle}
            backendOk={backendOk}
            onRefresh={onRefresh}
            refreshing={refreshing}
          />
          {children}
        </main>
      </div>

    </div>
  );
}

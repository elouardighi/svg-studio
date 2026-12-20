"use client";

import { useAuthHydrated, useAuthStore } from "@/stores/auth";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Sidebar } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { Spinner } from "@/components/ui/feedback";

export function AppShell({ children }: { children: React.ReactNode }) {
  const token = useAuthStore((s) => s.token);
  const hydrated = useAuthHydrated();
  const router = useRouter();

  useEffect(() => {
    if (hydrated && !token) router.replace("/login");
  }, [hydrated, token, router]);

  if (!hydrated) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner size={22} />
      </div>
    );
  }
  if (!token) return null;

  return (
    <div className="min-h-screen">
      <Sidebar />
      <div className="pl-[224px]">
        <Topbar />
        <main className="mx-auto w-full max-w-[1440px] px-6 py-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
}

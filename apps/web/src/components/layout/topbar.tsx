"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { BookOpen, LogOut, UserRound } from "lucide-react";
import { useAuthStore } from "@/stores/auth";
import { Button } from "@/components/ui/button";

export function Topbar() {
  const { user, logout } = useAuthStore();
  const router = useRouter();
  return (
    <header className="sticky top-0 z-30 flex h-[52px] items-center justify-between border-b border-edge bg-bg/80 px-6 backdrop-blur-xl lg:px-8">
      <div className="text-[12px] text-muted">
        Local-first creative workspace
      </div>
      <div className="flex items-center gap-2">
        <Link href="/docs" className="hidden items-center gap-1.5 rounded-lg px-2 py-1 text-[12px] text-muted transition hover:bg-white/5 hover:text-ink sm:flex">
          <BookOpen size={13} /> API docs
        </Link>
        <div className="hidden h-4 w-px bg-edge sm:block" />
        <div className="flex items-center gap-2 rounded-xl border border-edge bg-white/[0.03] py-1 pl-1.5 pr-1">
          <div className="flex h-6 w-6 items-center justify-center rounded-lg bg-accent/20 text-accent">
            <UserRound size={13} />
          </div>
          <div className="hidden text-[12px] font-medium leading-none sm:block">{user?.name || user?.email?.split("@")[0] || "Creator"}</div>
          <Button
            variant="ghost"
            size="icon-sm"
            title="Sign out"
            onClick={() => {
              logout();
              router.replace("/login");
            }}
          >
            <LogOut size={13} />
          </Button>
        </div>
      </div>
    </header>
  );
}

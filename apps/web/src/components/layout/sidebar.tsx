"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Clapperboard,
  Cpu,
  Download,
  FolderKanban,
  House,
  KeyRound,
  Library,
  ListVideo,
  MemoryStick,
  Plug,
  Plus,
  Settings,
  Sparkles,
  Users,
} from "lucide-react";
import { cn } from "@/lib/utils";

const SECTIONS = [
  {
    label: "Create",
    items: [
      { href: "/dashboard", label: "Dashboard", icon: House },
      { href: "/projects/new", label: "New project", icon: Plus },
    ],
  },
  {
    label: "Library",
    items: [
      { href: "/series", label: "Series", icon: FolderKanban },
      { href: "/memories", label: "Memory shelf", icon: MemoryStick },
      { href: "/characters", label: "Characters", icon: Users },
      { href: "/assets", label: "Assets", icon: Library },
    ],
  },
  {
    label: "Production",
    items: [
      { href: "/renders", label: "Renders", icon: ListVideo },
      { href: "/exports", label: "Exports", icon: Download },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { href: "/settings/providers", label: "AI providers", icon: Sparkles },
      { href: "/settings/local-ai", label: "Local AI", icon: Cpu },
      { href: "/settings/mcp", label: "MCP center", icon: Plug },
      { href: "/settings/developer", label: "Developer", icon: KeyRound },
    ],
  },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="fixed inset-y-0 left-0 z-40 flex w-[224px] flex-col border-r border-edge bg-panel/70 backdrop-blur-xl">
      <Link href="/dashboard" className="flex items-center gap-2.5 px-5 pb-4 pt-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-2 text-[#120b24] shadow-glow">
          <Clapperboard size={17} strokeWidth={2.4} />
        </div>
        <div>
          <div className="text-[14px] font-semibold leading-none tracking-tight">SVG Studio</div>
          <div className="mt-1 text-[10px] uppercase tracking-[0.18em] text-muted">Vector stories</div>
        </div>
      </Link>

      <nav className="flex-1 space-y-5 overflow-y-auto px-3 pb-4">
        {SECTIONS.map((section) => (
          <div key={section.label}>
            <div className="px-2 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-muted/70">
              {section.label}
            </div>
            <div className="space-y-0.5">
              {section.items.map((item) => {
                const active = pathname === item.href || (item.href !== "/dashboard" && pathname.startsWith(item.href));
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "group flex items-center gap-2.5 rounded-lg px-2.5 py-[7px] text-[12.5px] font-medium transition-colors",
                      active ? "bg-accent/[0.13] text-ink" : "text-muted hover:bg-white/[0.04] hover:text-ink"
                    )}
                  >
                    <item.icon size={15} className={cn(active ? "text-accent" : "text-muted group-hover:text-ink")} />
                    {item.label}
                    {active && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-accent" />}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-edge px-3 py-2">
        <Link
          href="/settings"
          className={cn(
            "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[12.5px] font-medium transition-colors",
            pathname === "/settings" ? "bg-accent/[0.13] text-ink" : "text-muted hover:bg-white/[0.04] hover:text-ink"
          )}
        >
          <Settings size={15} /> Settings
        </Link>
      </div>
    </aside>
  );
}

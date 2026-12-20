"use client";

import { cn } from "@/lib/utils";

export function Tabs({
  tabs,
  value,
  onChange,
  className,
  compact,
}: {
  tabs: { value: string; label: string; icon?: React.ReactNode }[];
  value: string;
  onChange: (value: string) => void;
  className?: string;
  compact?: boolean;
}) {
  return (
    <div className={cn("flex items-center gap-1 rounded-xl border border-edge bg-white/[0.02] p-1", className)} role="tablist">
      {tabs.map((tab) => (
        <button
          key={tab.value}
          role="tab"
          aria-selected={value === tab.value}
          onClick={() => onChange(tab.value)}
          className={cn(
            "flex flex-1 items-center justify-center gap-1.5 rounded-lg font-medium transition-all",
            compact ? "px-2 py-1 text-[11px]" : "px-3 py-1.5 text-[12.5px]",
            value === tab.value ? "bg-white/[0.08] text-ink shadow-sm" : "text-muted hover:text-ink"
          )}
        >
          {tab.icon}
          {tab.label}
        </button>
      ))}
    </div>
  );
}

export function SegmentedControl({
  options,
  value,
  onChange,
  className,
}: {
  options: { value: string; label: string }[];
  value: string;
  onChange: (v: string) => void;
  className?: string;
}) {
  return (
    <div className={cn("inline-flex rounded-lg border border-edge bg-white/[0.02] p-0.5", className)}>
      {options.map((o) => (
        <button
          key={o.value}
          onClick={() => onChange(o.value)}
          className={cn(
            "rounded-md px-2.5 py-1 text-[11.5px] font-medium transition",
            value === o.value ? "bg-accent/20 text-accent" : "text-muted hover:text-ink"
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

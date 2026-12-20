"use client";

import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import { useToastStore } from "@/stores/toast";
import { cn } from "@/lib/utils";

export function Toaster() {
  const { toasts, dismiss } = useToastStore();
  return (
    <div className="pointer-events-none fixed bottom-5 right-5 z-[100] flex w-[340px] flex-col gap-2">
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            layout
            initial={{ opacity: 0, y: 12, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, x: 30, scale: 0.97 }}
            className={cn(
              "pointer-events-auto flex items-start gap-3 rounded-xl border bg-panel/95 p-3.5 shadow-panel backdrop-blur-xl",
              t.variant === "error" ? "border-danger/30" : t.variant === "success" ? "border-success/25" : "border-edge"
            )}
          >
            <div className="mt-0.5">
              {t.variant === "success" ? (
                <CheckCircle2 size={16} className="text-success" />
              ) : t.variant === "error" ? (
                <AlertTriangle size={16} className="text-danger" />
              ) : (
                <Info size={16} className="text-accent-2" />
              )}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-[13px] font-medium leading-snug">{t.title}</p>
              {t.description && <p className="mt-0.5 break-words text-[12px] leading-snug text-muted">{t.description}</p>}
            </div>
            <button onClick={() => dismiss(t.id)} className="text-muted hover:text-ink">
              <X size={13} />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}

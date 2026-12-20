"use client";

import { cva, type VariantProps } from "class-variance-authority";
import { forwardRef } from "react";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-xl text-sm font-medium transition-all focus-ring disabled:pointer-events-none disabled:opacity-45 active:scale-[0.985] whitespace-nowrap",
  {
    variants: {
      variant: {
        default: "bg-accent text-[#1a1030] hover:bg-accent/90 shadow-[0_4px_24px_-8px_rgba(167,139,250,0.6)]",
        secondary: "bg-white/[0.06] text-ink hover:bg-white/[0.1] border border-edge",
        outline: "border border-edge bg-transparent text-ink hover:bg-white/[0.05]",
        ghost: "text-muted hover:text-ink hover:bg-white/[0.06]",
        destructive: "bg-danger/15 text-danger hover:bg-danger/25 border border-danger/25",
        accent2: "bg-accent-2/15 text-accent-2 hover:bg-accent-2/25 border border-accent-2/25",
        link: "text-accent underline-offset-4 hover:underline p-0 h-auto",
      },
      size: {
        sm: "h-8 px-3 text-xs",
        default: "h-9 px-4",
        lg: "h-11 px-6 text-[15px]",
        icon: "h-9 w-9",
        "icon-sm": "h-7 w-7 rounded-lg",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button ref={ref} className={cn(buttonVariants({ variant, size }), className)} {...props} />
  )
);
Button.displayName = "Button";
export { buttonVariants };

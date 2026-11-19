import * as React from "react";
import { cn } from "../../lib/utils";

export function Badge({ className, variant = "secondary", ...props }) {
  const variants = {
    secondary: "bg-secondary text-secondary-foreground",
    outline: "border border-border text-foreground",
    success: "bg-green-100 text-green-900",
    warning: "bg-amber-100 text-amber-900",
    destructive: "bg-red-100 text-red-900",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium",
        variants[variant] || variants.secondary,
        className
      )}
      {...props}
    />
  );
}

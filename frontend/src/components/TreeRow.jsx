import { ChevronDown, ChevronRight } from "lucide-react";
import { cn } from "../lib/utils";

const PADDING = {
  0: "pl-2",
  1: "pl-6",
  2: "pl-12",
  3: "pl-[4.5rem]",
  4: "pl-24",
};

export function TreeRow({
  depth,
  label,
  open,
  onToggle,
  selected = false,
  onClick,
}) {
  const expandable = typeof open === "boolean";

  return (
    <button
      type="button"
      onClick={onClick || onToggle}
      aria-expanded={expandable ? open : undefined}
      className={cn(
        "flex w-full items-center gap-1 rounded-md px-2 py-1.5 text-left text-sm transition-colors hover:bg-accent",
        PADDING[depth] || PADDING[0],
        selected && "bg-accent font-semibold"
      )}
    >
      {expandable ? (
        open ? (
          <ChevronDown className="h-4 w-4 shrink-0" />
        ) : (
          <ChevronRight className="h-4 w-4 shrink-0" />
        )
      ) : null}
      <span className="truncate">{label}</span>
    </button>
  );
}

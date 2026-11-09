import { AlertCircle, Loader2 } from "lucide-react";

import { cn } from "@/lib/cn";
import type { DocumentStatus } from "@/types";

interface StatusBadgeProps {
  status: DocumentStatus;
  className?: string;
}

export function StatusBadge({ status, className }: StatusBadgeProps) {
  if (status === "indexed") {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full bg-success/10 px-2.5 py-1 font-mono text-label-sm text-success",
          className,
        )}
      >
        <span className="h-1.5 w-1.5 rounded-full bg-success" />
        Indexé
      </span>
    );
  }

  if (status === "pending") {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded-full bg-warning/10 px-2.5 py-1 font-mono text-label-sm text-warning",
          className,
        )}
      >
        <Loader2 size={12} strokeWidth={2} className="animate-spin" />
        Indexation…
      </span>
    );
  }

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full bg-danger/10 px-2.5 py-1 font-mono text-label-sm text-danger",
        className,
      )}
    >
      <AlertCircle size={12} strokeWidth={2} />
      Échec
    </span>
  );
}

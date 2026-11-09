import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
  tone?: "default" | "warning";
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
  tone = "default",
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-2xl border border-dashed border-outline-variant/70 bg-surface-container-low/60 px-space-lg py-space-xl text-center",
        tone === "warning" && "border-tertiary/40 bg-tertiary-container/5",
        className,
      )}
    >
      <div
        className={cn(
          "mb-space-md flex h-12 w-12 items-center justify-center rounded-xl bg-primary-container/10 text-primary",
          tone === "warning" && "bg-tertiary-container/15 text-tertiary",
        )}
      >
        {icon}
      </div>
      <h2 className="text-headline-md text-on-surface">{title}</h2>
      <p className="mt-1 max-w-md text-body-sm text-on-surface-variant">{description}</p>
      {action && <div className="mt-space-lg">{action}</div>}
    </div>
  );
}

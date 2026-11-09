import { FileText } from "lucide-react";

import { cn } from "@/lib/cn";
import { formatScore } from "@/lib/format";
import type { Source } from "@/types";

interface SourceChipProps {
  source: Source;
  active?: boolean;
  onClick: (source: Source) => void;
}

export function SourceChip({ source, active = false, onClick }: SourceChipProps) {
  return (
    <button
      type="button"
      onClick={() => onClick(source)}
      className={cn(
        "flex max-w-full items-center gap-1.5 rounded-lg px-2.5 py-1 font-mono text-label-sm transition-colors",
        active
          ? "bg-surface-container-high text-primary shadow-subtle ring-1 ring-primary/40"
          : "bg-surface-container-low text-on-surface-variant hover:bg-surface-container hover:text-on-surface",
      )}
      title={`${source.filename}${source.page !== null ? ` · page ${source.page}` : ""}`}
    >
      {active ? (
        <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-secondary" />
      ) : (
        <FileText size={12} strokeWidth={1.5} className="shrink-0 text-outline" />
      )}
      <span className="shrink-0 text-outline">[{source.index}]</span>
      <span className="max-w-[150px] truncate text-on-surface">{source.filename}</span>
      {source.page !== null && (
        <span className="hidden shrink-0 text-outline sm:inline">p.{source.page}</span>
      )}
      <span
        className={cn(
          "shrink-0 text-[10px]",
          active ? "text-secondary" : "text-outline",
        )}
      >
        {formatScore(source.score)}
      </span>
    </button>
  );
}

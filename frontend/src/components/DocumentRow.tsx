import { MessageSquare, Trash2 } from "lucide-react";

import { StatusBadge } from "@/components/StatusBadge";
import { cn } from "@/lib/cn";
import { fileKind, formatBytes, formatDate } from "@/lib/format";
import type { DocumentRecord } from "@/types";

interface DocumentRowProps {
  document: DocumentRecord;
  onChat: (document: DocumentRecord) => void;
  onDelete: (document: DocumentRecord) => void;
}

const iconTone: Record<string, string> = {
  PDF: "bg-danger/10 text-danger",
  DOCX: "bg-primary/10 text-primary",
  PPTX: "bg-secondary/10 text-secondary",
  MD: "bg-tertiary/10 text-tertiary",
  TXT: "bg-surface-container-high text-outline",
};

export function DocumentRow({ document, onChat, onDelete }: DocumentRowProps) {
  const kind = fileKind(document.filename);

  return (
    <tr
      className={cn(
        "group transition-colors hover:bg-surface-container",
        document.status === "failed" && "bg-danger/5",
      )}
    >
      <td className="px-4 py-3.5">
        <div className="flex min-w-0 items-center gap-3">
          <div
            className={cn(
              "flex h-8 w-8 shrink-0 items-center justify-center rounded-lg font-mono text-[10px] font-bold",
              iconTone[kind] ?? iconTone.TXT,
            )}
          >
            {kind === "FICHIER" ? "F" : kind}
          </div>
          <div className="flex min-w-0 flex-col">
            <span className="truncate text-body-sm font-medium text-on-surface transition-colors group-hover:text-primary">
              {document.filename}
            </span>
            <span
              className={cn(
                "truncate font-mono text-label-sm",
                document.status === "failed" ? "text-danger" : "text-outline",
              )}
              title={document.error_message ?? document.mime_type}
            >
              {document.status === "failed"
                ? document.error_message ?? "Indexation impossible"
                : document.mime_type}
            </span>
          </div>
        </div>
      </td>
      <td className="px-4 py-3.5">
        <span className="rounded bg-surface-container px-2 py-0.5 font-mono text-label-sm text-on-surface-variant">
          {kind}
        </span>
      </td>
      <td className="whitespace-nowrap px-4 py-3.5 font-mono text-label-sm text-on-surface-variant">
        {formatBytes(document.size)}
      </td>
      <td className="whitespace-nowrap px-4 py-3.5 text-body-sm text-on-surface-variant">
        {formatDate(document.created_at)}
      </td>
      <td className="px-4 py-3.5">
        <StatusBadge status={document.status} />
      </td>
      <td className="px-4 py-3.5">
        <div className="flex items-center justify-end gap-1">
          <button
            type="button"
            onClick={() => onChat(document)}
            className="icon-button"
            title="Discuter avec ce document"
            aria-label={`Discuter avec ${document.filename}`}
            disabled={document.status !== "indexed"}
          >
            <MessageSquare size={17} strokeWidth={1.5} />
          </button>
          <button
            type="button"
            onClick={() => onDelete(document)}
            className="icon-button hover:bg-danger/10 hover:text-danger"
            title="Supprimer le document"
            aria-label={`Supprimer ${document.filename}`}
          >
            <Trash2 size={17} strokeWidth={1.5} />
          </button>
        </div>
      </td>
    </tr>
  );
}

import { useEffect, useState } from "react";
import {
  Check,
  Copy,
  FileText,
  Hash,
  MessageSquarePlus,
  Quote,
  ScanSearch,
  X,
} from "lucide-react";

import { formatScore, fileKind } from "@/lib/format";
import type { Source } from "@/types";

interface SourcePanelProps {
  source: Source;
  onClose: () => void;
  onAskExcerpt: (source: Source) => void;
}

export function SourcePanel({ source, onClose, onAskExcerpt }: SourcePanelProps) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setCopied(false);
  }, [source]);

  useEffect(() => {
    if (!copied) return;
    const timer = window.setTimeout(() => setCopied(false), 1800);
    return () => window.clearTimeout(timer);
  }, [copied]);

  const copyExcerpt = async () => {
    try {
      await navigator.clipboard.writeText(
        `${source.filename}${source.page !== null ? ` · page ${source.page}` : ""}\n\n${source.excerpt}`,
      );
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  return (
    <aside
      className="flex h-full min-h-0 w-full flex-col overflow-hidden border-outline-variant/60 bg-surface-container-low xl:rounded-2xl xl:border"
      aria-label="Source inspectée"
    >
      <div className="flex items-center justify-between gap-space-sm bg-surface-container px-space-md py-space-md">
        <div className="flex min-w-0 items-center gap-space-sm">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <FileText size={18} strokeWidth={1.5} />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1.5">
              <span className="font-mono text-label-sm uppercase tracking-wider text-outline">
                Source inspectée
              </span>
              <span className="h-1.5 w-1.5 rounded-full bg-secondary" />
            </div>
            <h2
              className="truncate text-body-sm font-semibold text-on-surface"
              title={source.filename}
            >
              {source.filename}
              {source.page !== null && (
                <span className="font-normal text-outline"> · Page {source.page}</span>
              )}
            </h2>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="icon-button shrink-0"
          aria-label="Fermer le panneau source"
          title="Fermer"
        >
          <X size={18} strokeWidth={1.5} />
        </button>
      </div>

      <div className="flex min-h-0 flex-1 flex-col gap-space-md overflow-y-auto p-space-md">
        <div className="flex flex-col gap-2 rounded-xl bg-surface-container p-space-sm">
          <div className="flex items-center justify-between gap-2 pb-1">
            <span className="font-mono text-label-sm text-outline">Score sémantique RAG</span>
            <div className="flex items-center gap-1.5 rounded-full bg-secondary/15 px-2 py-0.5">
              <span className="h-2 w-2 rounded-full bg-secondary" />
              <span className="font-mono text-label-sm font-semibold text-secondary">
                {formatScore(source.score)} de similarité
              </span>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2 font-mono text-label-sm text-on-surface-variant">
            <div className="flex items-center gap-1.5 rounded-lg bg-surface-container-high/50 p-1.5">
              <FileText size={14} strokeWidth={1.5} className="shrink-0 text-outline" />
              <span className="truncate">
                Type&nbsp;: <strong className="text-on-surface">{fileKind(source.filename)}</strong>
              </span>
            </div>
            <div className="flex items-center gap-1.5 rounded-lg bg-surface-container-high/50 p-1.5">
              <ScanSearch size={14} strokeWidth={1.5} className="shrink-0 text-outline" />
              <span className="truncate">
                Page&nbsp;:{" "}
                <strong className="text-on-surface">{source.page ?? "—"}</strong>
              </span>
            </div>
            <div className="flex items-center gap-1.5 rounded-lg bg-surface-container-high/50 p-1.5">
              <Hash size={14} strokeWidth={1.5} className="shrink-0 text-outline" />
              <span className="truncate">
                Citation&nbsp;: <strong className="text-on-surface">[{source.index}]</strong>
              </span>
            </div>
            <div className="flex items-center gap-1.5 rounded-lg bg-surface-container-high/50 p-1.5">
              <Quote size={14} strokeWidth={1.5} className="shrink-0 text-outline" />
              <span className="truncate">
                Score&nbsp;:{" "}
                <strong className="text-on-surface">{source.score.toFixed(3)}</strong>
              </span>
            </div>
          </div>
        </div>

        <div className="flex flex-col gap-space-xs">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <Quote size={16} strokeWidth={1.5} className="text-tertiary" />
              <h3 className="text-body-sm font-semibold text-on-surface">Extrait certifié</h3>
            </div>
            <span className="font-mono text-label-sm text-outline">
              {source.excerpt.length.toLocaleString("fr-FR")} car.
            </span>
          </div>

          <div className="relative overflow-hidden rounded-xl bg-surface-container p-space-md">
            <div className="mb-2 flex items-center gap-1 font-mono text-label-sm uppercase tracking-wider text-tertiary">
              <span className="inline-block h-2 w-2 rounded-full bg-tertiary" />
              Segment utilisé dans la réponse
            </div>
            <blockquote className="border-l-2 border-tertiary/70 pl-3 font-mono text-body-sm leading-relaxed text-on-surface">
              «&nbsp;{source.excerpt.trim()}&nbsp;»
            </blockquote>
          </div>
        </div>

        <p className="text-body-sm text-on-surface-variant">
          Extrait indexé à partir du document importé. La citation renvoie à ce passage tel
          qu'il apparaît dans la source, sans reformulation.
        </p>
      </div>

      <div className="flex flex-col gap-2 bg-surface-container p-space-md">
        <button
          type="button"
          onClick={() => void copyExcerpt()}
          className="flex h-9 w-full items-center justify-center gap-2 rounded-lg bg-secondary text-body-sm font-semibold text-on-secondary shadow-subtle transition-colors hover:bg-secondary/90"
        >
          {copied ? (
            <Check size={16} strokeWidth={2} />
          ) : (
            <Copy size={16} strokeWidth={1.5} />
          )}
          {copied ? "Extrait copié" : "Copier l'extrait"}
        </button>
        <button
          type="button"
          onClick={() => onAskExcerpt(source)}
          className="flex h-8 items-center justify-center gap-1.5 rounded-lg bg-surface-container-high px-2 text-label-sm text-on-surface transition-colors hover:bg-surface-container-highest"
        >
          <MessageSquarePlus size={15} strokeWidth={1.5} className="text-tertiary" />
          Interroger l'extrait
        </button>
      </div>
    </aside>
  );
}

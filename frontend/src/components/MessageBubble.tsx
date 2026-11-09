import { useEffect, useState } from "react";
import { AlertCircle, Check, Copy, Info } from "lucide-react";

import { LogoMark } from "@/components/Logo";
import { MarkdownContent } from "@/components/MarkdownContent";
import { SourceChip } from "@/components/SourceChip";
import { cn } from "@/lib/cn";
import { formatTime } from "@/lib/format";
import type { ChatMessage, Source } from "@/types";

interface MessageBubbleProps {
  message: ChatMessage;
  onOpenSource: (source: Source) => void;
  activeSourceIndex?: number | null;
}

function isRefusal(content: string): boolean {
  return content.trimStart().toLocaleLowerCase("fr").startsWith("je ne sais pas");
}

export function MessageBubble({
  message,
  onOpenSource,
  activeSourceIndex = null,
}: MessageBubbleProps) {
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timer = window.setTimeout(() => setCopied(false), 1800);
    return () => window.clearTimeout(timer);
  }, [copied]);

  const copyAnswer = async () => {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  if (message.role === "user") {
    return (
      <div className="flex animate-fade-up flex-col items-end gap-1.5">
        <div className="flex items-center gap-2 pr-1 font-mono text-label-sm text-outline">
          <span>Vous</span>
          <span aria-hidden="true">·</span>
          <time dateTime={message.created_at}>{formatTime(message.created_at)}</time>
        </div>
        <div className="max-w-[85%] rounded-2xl rounded-tr-md bg-primary-container px-4 py-3 text-body-md text-white shadow-subtle sm:max-w-[75%]">
          <p className="whitespace-pre-wrap break-words">{message.content}</p>
        </div>
      </div>
    );
  }

  const refusal = !message.streaming && isRefusal(message.content);

  return (
    <div className="flex animate-fade-up gap-space-sm sm:gap-space-md">
      <LogoMark size={32} className="mt-5" />

      <div className="flex min-w-0 flex-1 flex-col gap-space-sm">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
          <span className="text-body-sm font-semibold text-on-surface">DocMind Engine</span>
          <span className="font-mono text-label-sm text-outline">RAG sourcé</span>
          {!message.streaming && !message.failed && (
            <>
              <span className="text-outline" aria-hidden="true">
                ·
              </span>
              <span
                className={cn(
                  "flex items-center gap-1.5 font-mono text-label-sm",
                  message.sources.length > 0 ? "text-secondary" : "text-warning",
                )}
              >
                <span
                  className={cn(
                    "h-1.5 w-1.5 rounded-full",
                    message.sources.length > 0 ? "bg-secondary" : "bg-warning",
                  )}
                />
                {message.sources.length > 0
                  ? `${message.sources.length} source${message.sources.length > 1 ? "s" : ""} validée${message.sources.length > 1 ? "s" : ""}`
                  : "aucune source"}
              </span>
            </>
          )}
          {message.streaming && (
            <span className="flex items-center gap-1.5 font-mono text-label-sm text-primary">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary" />
              génération en cours
            </span>
          )}
        </div>

        <div className="flex flex-col gap-space-md">
          {message.failed ? (
            <div className="flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/5 p-space-md text-body-sm text-danger">
              <AlertCircle size={17} strokeWidth={1.5} className="mt-0.5 shrink-0" />
              <p>{message.content}</p>
            </div>
          ) : refusal ? (
            <div className="rounded-xl border border-tertiary/35 bg-tertiary-container/10 p-space-md">
              <div className="flex items-start gap-space-sm">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-tertiary/15 text-tertiary">
                  <Info size={17} strokeWidth={1.5} />
                </div>
                <div className="min-w-0">
                  <h3 className="text-body-sm font-semibold text-on-surface">
                    Information non trouvée dans l'index actif
                  </h3>
                  <p className="mt-1 text-body-sm text-on-surface-variant">
                    {message.content}
                  </p>
                  <p className="mt-2 font-mono text-label-sm uppercase tracking-wider text-tertiary">
                    Aucune réponse inventée · Importez le document concerné ou élargissez la
                    recherche.
                  </p>
                </div>
              </div>
            </div>
          ) : message.streaming && !message.content ? (
            <div className="flex h-16 items-center gap-2 rounded-xl border border-outline-variant/50 bg-surface-container-low px-space-md">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary" />
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary [animation-delay:150ms]" />
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary [animation-delay:300ms]" />
              <span className="ml-1 font-mono text-label-sm text-outline">
                Recherche des passages pertinents…
              </span>
            </div>
          ) : (
            <div className="rounded-xl border border-outline-variant/45 bg-surface-container-low/70 p-space-md shadow-subtle">
              <MarkdownContent
                content={message.content}
                sources={message.sources}
                onCitation={onOpenSource}
              />
              {message.streaming && (
                <span className="ml-0.5 inline-block h-4 w-1.5 animate-blink rounded-sm bg-primary align-middle" />
              )}
            </div>
          )}

          {!message.streaming && !message.failed && message.sources.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-label-sm uppercase tracking-wider text-outline">
                Citations :
              </span>
              {message.sources.map((source) => (
                <SourceChip
                  key={`${source.index}-${source.filename}`}
                  source={source}
                  active={activeSourceIndex === source.index}
                  onClick={onOpenSource}
                />
              ))}
            </div>
          )}

          {!message.streaming && !message.failed && message.content && (
            <div className="flex items-center justify-between gap-space-sm">
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => void copyAnswer()}
                  className={cn(
                    "flex items-center gap-1.5 rounded-lg px-2 py-1 font-mono text-label-sm text-outline transition-colors hover:bg-surface-container hover:text-on-surface",
                    copied && "text-secondary",
                  )}
                  title="Copier la réponse"
                >
                  {copied ? (
                    <Check size={14} strokeWidth={2} />
                  ) : (
                    <Copy size={14} strokeWidth={1.5} />
                  )}
                  {copied ? "Copié" : "Copier"}
                </button>
              </div>
              <time
                className="font-mono text-label-sm text-outline"
                dateTime={message.created_at}
              >
                {formatTime(message.created_at)}
              </time>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

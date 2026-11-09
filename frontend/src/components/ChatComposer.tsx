import { useEffect, useRef } from "react";
import { ArrowUp, AtSign, Paperclip, Square, Zap } from "lucide-react";

interface ChatComposerProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onStop: () => void;
  onAttach: () => void;
  streaming: boolean;
  disabled?: boolean;
  selectedDocumentsCount: number;
}

export function ChatComposer({
  value,
  onChange,
  onSubmit,
  onStop,
  onAttach,
  streaming,
  disabled = false,
  selectedDocumentsCount,
}: ChatComposerProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 160)}px`;
  }, [value]);

  const canSend = value.trim().length > 0 && !disabled && !streaming;

  return (
    <div className="flex flex-col gap-2">
      <div className="relative rounded-xl border border-outline-variant/60 bg-surface-container-low p-space-sm shadow-subtle transition-shadow focus-within:ring-2 focus-within:ring-primary-container">
        <textarea
          id="chat-question"
          ref={textareaRef}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (
              event.key === "Enter" &&
              !event.shiftKey &&
              !event.nativeEvent.isComposing
            ) {
              event.preventDefault();
              if (canSend) onSubmit();
            }
          }}
          rows={1}
          disabled={disabled}
          className="max-h-40 w-full resize-none bg-transparent px-space-xs pt-1 text-body-md text-on-surface placeholder:text-outline focus:outline-none disabled:opacity-60"
          placeholder="Posez une question sur vos documents indexés..."
          aria-label="Votre question"
        />
        <div className="mt-1 flex items-center justify-between gap-space-sm">
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={onAttach}
              className="rounded-lg p-1.5 text-outline transition-colors hover:bg-surface-container hover:text-on-surface"
              title="Gérer les documents"
              aria-label="Gérer les documents"
            >
              <Paperclip size={18} strokeWidth={1.5} />
            </button>
            <button
              type="button"
              onClick={() => onChange(`${value}@`)}
              className="rounded-lg p-1.5 text-outline transition-colors hover:bg-surface-container hover:text-on-surface"
              title="Mentionner un document"
              aria-label="Mentionner un document"
            >
              <AtSign size={18} strokeWidth={1.5} />
            </button>
            <span
              className="flex items-center gap-1 rounded-lg px-1.5 py-1 font-mono text-label-sm text-secondary"
              title={`RAG strict · ${selectedDocumentsCount > 0 ? `${selectedDocumentsCount} document(s) filtré(s)` : "tous les documents"}`}
            >
              <Zap size={16} strokeWidth={1.5} />
              <span className="hidden sm:inline">RAG strict</span>
            </span>
          </div>

          <div className="flex items-center gap-space-sm">
            <span className="hidden font-mono text-label-sm text-outline sm:inline">
              {streaming ? "Génération…" : "Entrée pour envoyer"}
            </span>
            {streaming ? (
              <button
                type="button"
                onClick={onStop}
                className="flex h-8 items-center gap-1.5 rounded-lg border border-outline-variant px-3 text-body-sm text-on-surface-variant transition-colors hover:bg-surface-container"
              >
                <Square size={13} strokeWidth={2} />
                Arrêter
              </button>
            ) : (
              <button
                type="button"
                onClick={onSubmit}
                disabled={!canSend}
                className="flex h-8 items-center gap-1.5 rounded-lg bg-primary-container px-3 text-body-sm font-medium text-on-primary-container shadow-subtle transition-all hover:bg-primary-container/90 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Envoyer
                <ArrowUp size={15} strokeWidth={2} />
              </button>
            )}
          </div>
        </div>
      </div>
      <p className="text-center font-mono text-label-sm text-outline">
        DocMind vérifie chaque assertion avec ses documents sources. Les citations sont
        vérifiables en un clic.
      </p>
    </div>
  );
}

import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  ArrowUpRight,
  Check,
  Files,
  Link2,
  MoreHorizontal,
  Share2,
  SlidersHorizontal,
  Trash2,
} from "lucide-react";

import { deleteConversation, getConversation } from "@/api/client";
import { streamChat } from "@/api/chat";
import { ChatComposer } from "@/components/ChatComposer";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { ErrorBanner } from "@/components/ErrorBanner";
import { LogoMark } from "@/components/Logo";
import { MessageBubble } from "@/components/MessageBubble";
import { SidebarTrigger } from "@/components/SidebarTrigger";
import { SourcePanel } from "@/components/SourcePanel";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useAppData } from "@/context/AppDataContext";
import { useTheme } from "@/hooks/useTheme";
import { cn } from "@/lib/cn";
import type { ChatMessage, DocumentRecord, Source } from "@/types";

const SUGGESTIONS = [
  "Résume les points clés de mes documents.",
  "Quelles échéances ou dates importantes sont mentionnées ?",
  "Compare les spécifications techniques des documents importés.",
];

function documentLabel(document: DocumentRecord): string {
  return document.filename;
}

export function ChatPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeConversationId = searchParams.get("conversation");
  const documentParam = searchParams.get("document");

  const {
    conversations,
    documents,
    error: dataError,
    clearError,
    refreshConversations,
  } = useAppData();
  const { theme, toggleTheme } = useTheme();

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [loadingConversation, setLoadingConversation] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeSource, setActiveSource] = useState<Source | null>(null);
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<string[]>([]);
  const [documentFilterOpen, setDocumentFilterOpen] = useState(false);
  const [documentDraft, setDocumentDraft] = useState<string[]>([]);
  const [linkCopied, setLinkCopied] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const skipNextLoadRef = useRef<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const indexedDocuments = useMemo(
    () => documents.filter((document) => document.status === "indexed"),
    [documents],
  );

  useEffect(() => {
    setSelectedDocumentIds(
      documentParam ? documentParam.split(",").filter(Boolean) : [],
    );
  }, [documentParam]);

  useEffect(() => {
    if (!linkCopied) return;
    const timer = window.setTimeout(() => setLinkCopied(false), 1800);
    return () => window.clearTimeout(timer);
  }, [linkCopied]);

  useEffect(() => {
    if (!activeConversationId) {
      abortRef.current?.abort();
      abortRef.current = null;
      setStreaming(false);
      setMessages([]);
      setActiveSource(null);
      setLoadingConversation(false);
      return;
    }

    if (skipNextLoadRef.current === activeConversationId) {
      skipNextLoadRef.current = null;
      return;
    }

    let cancelled = false;
    setLoadingConversation(true);
    getConversation(activeConversationId)
      .then((conversation) => {
        if (cancelled) return;
        setMessages(
          conversation.messages.map((message) => ({
            id: message.id,
            role: message.role,
            content: message.content,
            sources: Array.isArray(message.sources) ? message.sources : [],
            created_at: message.created_at,
          })),
        );
        setError(null);
      })
      .catch(() => {
        if (!cancelled) {
          setError("Cette conversation est introuvable ou n'a pas pu être chargée.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingConversation(false);
      });

    return () => {
      cancelled = true;
    };
  }, [activeConversationId]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: streaming ? "auto" : "smooth",
      block: "end",
    });
  }, [messages, streaming]);

  useEffect(() => {
    return () => abortRef.current?.abort();
  }, []);

  const activeConversation = conversations.find(
    (conversation) => conversation.id === activeConversationId,
  );
  const firstQuestion = messages.find((message) => message.role === "user");
  const title =
    activeConversation?.title ??
    (firstQuestion ? firstQuestion.content.slice(0, 80) : "Nouvelle conversation");

  const sendQuestion = async (rawQuestion: string) => {
    const question = rawQuestion.trim();
    if (!question || streaming) return;

    setInput("");
    setError(null);
    setActiveSource(null);
    setStreaming(true);

    const now = new Date().toISOString();
    const userMessage: ChatMessage = {
      id: `local-user-${Date.now()}`,
      role: "user",
      content: question,
      sources: [],
      created_at: now,
    };
    const assistantId = `local-assistant-${Date.now()}`;
    const assistantMessage: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      sources: [],
      created_at: now,
      streaming: true,
    };
    setMessages((current) => [...current, userMessage, assistantMessage]);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamChat(
        {
          message: question,
          conversation_id: activeConversationId,
          document_ids: selectedDocumentIds.length > 0 ? selectedDocumentIds : null,
        },
        {
          onToken: (token) => {
            setMessages((current) =>
              current.map((message) =>
                message.id === assistantId
                  ? { ...message, content: `${message.content}${token}` }
                  : message,
              ),
            );
          },
          onSources: (event) => {
            setMessages((current) =>
              current.map((message) =>
                message.id === assistantId
                  ? {
                      ...message,
                      content: event.answer,
                      sources: event.sources,
                      streaming: false,
                    }
                  : message,
              ),
            );
            setStreaming(false);
            void refreshConversations();
            if (!activeConversationId) {
              skipNextLoadRef.current = event.conversation_id;
              const next = new URLSearchParams();
              next.set("conversation", event.conversation_id);
              if (selectedDocumentIds.length > 0) {
                next.set("document", selectedDocumentIds.join(","));
              }
              setSearchParams(next, { replace: true });
            }
          },
          onError: (message) => {
            setMessages((current) =>
              current.map((item) =>
                item.id === assistantId
                  ? {
                      ...item,
                      content: message,
                      streaming: false,
                      failed: true,
                    }
                  : item,
              ),
            );
            setStreaming(false);
            setError(message);
            void refreshConversations();
          },
        },
        controller.signal,
      );
    } catch (streamError) {
      if (!controller.signal.aborted) {
        const message =
          streamError instanceof Error
            ? streamError.message
            : "La génération a échoué. Réessayez.";
        setMessages((current) =>
          current.map((item) =>
            item.id === assistantId
              ? { ...item, content: message, streaming: false, failed: true }
              : item,
          ),
        );
        setError(message);
        void refreshConversations();
      }
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
      }
      setStreaming(false);
    }
  };

  const stopStreaming = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setStreaming(false);
    setMessages((current) =>
      current.map((message) =>
        message.streaming
          ? {
              ...message,
              content: message.content || "Réponse interrompue.",
              streaming: false,
            }
          : message,
      ),
    );
  };

  const askExcerpt = (source: Source) => {
    const page = source.page !== null ? ` (page ${source.page})` : "";
    setInput(
      `Explique cet extrait de ${source.filename}${page} :\n\n« ${source.excerpt.slice(0, 600)} »`,
    );
    setActiveSource(null);
    window.setTimeout(() => {
      document.getElementById("chat-question")?.focus();
    }, 50);
  };

  const shareConversation = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setLinkCopied(true);
    } catch {
      setLinkCopied(false);
    }
  };

  const confirmDeleteConversation = async () => {
    if (!activeConversationId) return;
    setDeleting(true);
    try {
      await deleteConversation(activeConversationId);
      setDeleteOpen(false);
      setMenuOpen(false);
      setMessages([]);
      navigate("/chat");
      await refreshConversations();
    } catch {
      setError("La conversation n'a pas pu être supprimée.");
    } finally {
      setDeleting(false);
    }
  };

  const applyDocumentFilter = (documentIds: string[]) => {
    setSelectedDocumentIds(documentIds);
    const next = new URLSearchParams(searchParams);
    if (documentIds.length > 0) {
      next.set("document", documentIds.join(","));
    } else {
      next.delete("document");
    }
    setSearchParams(next, { replace: true });
    setDocumentFilterOpen(false);
  };

  const openDocumentFilter = () => {
    setDocumentDraft(selectedDocumentIds);
    setDocumentFilterOpen(true);
  };

  const visibleError = error ?? dataError;

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-surface">
      <header className="z-30 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-outline-variant/50 bg-surface/80 px-3 backdrop-blur-xl sm:px-4 lg:px-6">
        <div className="flex min-w-0 items-center gap-2">
          <SidebarTrigger />
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h1 className="truncate text-body-sm font-semibold text-on-surface sm:text-headline-sm">
                {title}
              </h1>
              <span className="hidden shrink-0 items-center gap-1.5 rounded-full bg-success/10 px-2 py-0.5 font-mono text-label-sm text-success sm:inline-flex">
                <span className="h-1.5 w-1.5 rounded-full bg-success" />
                RAG actif
              </span>
            </div>
            <p className="hidden truncate font-mono text-label-sm text-outline md:block">
              Modèle RAG-Dense · réponses ancrées dans vos documents
            </p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-1">
          <button
            type="button"
            onClick={openDocumentFilter}
            className={cn(
              "flex h-8 items-center gap-1.5 rounded-lg border px-2 text-label-md transition-colors sm:px-2.5",
              selectedDocumentIds.length > 0
                ? "border-primary-container/40 bg-primary-container/10 text-primary"
                : "border-outline-variant/60 bg-surface-container-low text-on-surface-variant hover:bg-surface-container hover:text-on-surface",
            )}
            title="Filtrer la recherche par documents"
          >
            <SlidersHorizontal size={15} strokeWidth={1.5} />
            <span className="hidden md:inline">Filtrer par documents</span>
            {selectedDocumentIds.length > 0 && (
              <span className="rounded bg-primary-container/20 px-1 font-mono text-[10px]">
                {selectedDocumentIds.length}
              </span>
            )}
          </button>

          <ThemeToggle theme={theme} onToggle={toggleTheme} />

          <button
            type="button"
            onClick={() => void shareConversation()}
            className="icon-button"
            title="Copier le lien de la conversation"
            aria-label="Copier le lien de la conversation"
          >
            {linkCopied ? (
              <Check size={17} strokeWidth={1.5} className="text-secondary" />
            ) : (
              <Share2 size={17} strokeWidth={1.5} />
            )}
          </button>

          {activeConversationId && (
            <div className="relative">
              <button
                type="button"
                onClick={() => setMenuOpen((current) => !current)}
                className="icon-button"
                title="Plus d'actions"
                aria-label="Plus d'actions"
                aria-expanded={menuOpen}
              >
                <MoreHorizontal size={18} strokeWidth={1.5} />
              </button>
              {menuOpen && (
                <>
                  <button
                    type="button"
                    className="fixed inset-0 z-40 cursor-default"
                    onClick={() => setMenuOpen(false)}
                    aria-label="Fermer le menu"
                    tabIndex={-1}
                  />
                  <div className="absolute right-0 top-10 z-50 w-60 rounded-xl border border-outline-variant/60 bg-surface-container-low p-1 shadow-float">
                    <button
                      type="button"
                      onClick={() => void shareConversation()}
                      className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-body-sm text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface"
                    >
                      <Link2 size={15} strokeWidth={1.5} />
                      Copier le lien
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setMenuOpen(false);
                        setDeleteOpen(true);
                      }}
                      className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-body-sm text-danger transition-colors hover:bg-danger/10"
                    >
                      <Trash2 size={15} strokeWidth={1.5} />
                      Supprimer la conversation
                    </button>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </header>

      {selectedDocumentIds.length > 0 && (
        <div className="flex h-9 shrink-0 items-center justify-between gap-2 border-b border-primary-container/20 bg-primary-container/10 px-3 text-body-sm text-primary sm:px-4 lg:px-6">
          <span className="flex min-w-0 items-center gap-2">
            <Files size={15} strokeWidth={1.5} className="shrink-0" />
            <span className="truncate">
              Recherche limitée à {selectedDocumentIds.length} document
              {selectedDocumentIds.length > 1 ? "s" : ""}
            </span>
          </span>
          <button
            type="button"
            onClick={() => applyDocumentFilter([])}
            className="shrink-0 font-mono text-label-sm underline decoration-primary/40 underline-offset-2 hover:decoration-primary"
          >
            Tout le corpus
          </button>
        </div>
      )}

      <main className="flex min-h-0 flex-1">
        <section className="flex min-w-0 flex-1 flex-col">
          <div className="min-h-0 flex-1 overflow-y-auto px-space-md sm:px-space-lg lg:px-space-xl">
            <div className="mx-auto flex w-full max-w-4xl flex-col gap-space-lg py-space-lg">
              {visibleError && (
                <ErrorBanner
                  message={visibleError}
                  onDismiss={() => {
                    setError(null);
                    clearError();
                  }}
                />
              )}

              {loadingConversation && messages.length === 0 ? (
                <div className="flex flex-col gap-3 rounded-xl border border-outline-variant/50 bg-surface-container-low p-space-lg">
                  <div className="h-4 w-1/3 animate-pulse rounded bg-surface-container-high" />
                  <div className="h-3 w-full animate-pulse rounded bg-surface-container" />
                  <div className="h-3 w-4/5 animate-pulse rounded bg-surface-container" />
                  <div className="h-3 w-2/3 animate-pulse rounded bg-surface-container" />
                </div>
              ) : messages.length === 0 ? (
                <div className="flex flex-col items-center pb-space-lg pt-space-xl text-center">
                  <LogoMark
                    size={56}
                    className="mb-space-md shadow-[0_18px_40px_-18px_rgba(79,70,229,0.8)]"
                  />
                  <p className="font-mono text-label-sm uppercase tracking-[0.18em] text-primary">
                    Moteur RAG d'entreprise
                  </p>
                  <h2 className="mt-2 max-w-2xl text-headline-xl-mobile text-on-surface sm:text-headline-xl">
                    L'IA qui cite ses sources avec certitude.
                  </h2>
                  <p className="mt-3 max-w-xl text-body-md text-on-surface-variant">
                    Interrogez vos documents d'entreprise sans hallucination. Chaque réponse
                    est ancrée dans les passages indexés, avec fichier, page et extrait
                    vérifiables.
                  </p>

                  <div className="mt-space-lg flex flex-wrap items-center justify-center gap-space-sm">
                    <button
                      type="button"
                      onClick={() => navigate("/documents")}
                      className="flex h-9 items-center gap-2 rounded-lg bg-primary-container px-4 text-body-sm font-medium text-on-primary-container shadow-subtle transition-colors hover:bg-primary-container/90"
                    >
                      <Files size={16} strokeWidth={1.5} />
                      Gérer mes documents
                      <span className="rounded bg-white/15 px-1.5 font-mono text-[10px]">
                        {documents.length}
                      </span>
                    </button>
                    <span className="font-mono text-label-sm text-outline">
                      {indexedDocuments.length} fichier
                      {indexedDocuments.length > 1 ? "s" : ""} interrogeable
                      {indexedDocuments.length > 1 ? "s" : ""}
                    </span>
                  </div>

                  <div className="mt-space-xl grid w-full max-w-2xl gap-space-sm text-left sm:grid-cols-3">
                    {SUGGESTIONS.map((suggestion) => (
                      <button
                        key={suggestion}
                        type="button"
                        onClick={() => setInput(suggestion)}
                        className="group flex flex-col justify-between gap-3 rounded-xl border border-outline-variant/60 bg-surface-container-low p-space-md text-left transition-colors hover:border-primary-container/50 hover:bg-surface-container"
                      >
                        <span className="text-body-sm text-on-surface">{suggestion}</span>
                        <ArrowUpRight
                          size={15}
                          strokeWidth={1.5}
                          className="self-end text-outline transition-colors group-hover:text-primary"
                        />
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((message) => (
                  <MessageBubble
                    key={message.id}
                    message={message}
                    onOpenSource={(source) => setActiveSource(source)}
                    activeSourceIndex={activeSource?.index ?? null}
                  />
                ))
              )}

              <div ref={messagesEndRef} className="h-px" />
            </div>
          </div>

          <div className="shrink-0 px-space-md pb-space-md sm:px-space-lg lg:px-space-xl">
            <div className="mx-auto w-full max-w-4xl">
              <ChatComposer
                value={input}
                onChange={setInput}
                onSubmit={() => void sendQuestion(input)}
                onStop={stopStreaming}
                onAttach={() => navigate("/documents")}
                streaming={streaming}
                selectedDocumentsCount={selectedDocumentIds.length}
              />
            </div>
          </div>
        </section>

        {activeSource && (
          <>
            <button
              type="button"
              className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm xl:hidden"
              onClick={() => setActiveSource(null)}
              aria-label="Fermer le panneau source"
            />
            <div className="fixed inset-y-0 right-0 z-50 w-full max-w-[440px] p-2 xl:static xl:z-auto xl:w-[380px] xl:max-w-none xl:shrink-0 xl:p-0 xl:py-space-md xl:pr-space-md">
              <SourcePanel
                source={activeSource}
                onClose={() => setActiveSource(null)}
                onAskExcerpt={askExcerpt}
              />
            </div>
          </>
        )}
      </main>

      {documentFilterOpen && (
        <>
          <button
            type="button"
            className="fixed inset-0 z-40 cursor-default"
            onClick={() => setDocumentFilterOpen(false)}
            aria-label="Fermer le filtre de documents"
            tabIndex={-1}
          />
          <div className="fixed inset-x-4 top-16 z-50 max-h-[70vh] overflow-y-auto rounded-xl border border-outline-variant/60 bg-surface-container-low p-space-md shadow-float sm:inset-x-auto sm:right-4 sm:w-80">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-body-sm font-semibold text-on-surface">
                  Filtrer par documents
                </h2>
                <p className="font-mono text-label-sm text-outline">
                  La recherche ignore les autres fichiers
                </p>
              </div>
              <span className="rounded bg-surface-container-high px-1.5 py-0.5 font-mono text-label-sm text-on-surface-variant">
                {documentDraft.length}
              </span>
            </div>

            <div className="mt-space-md flex max-h-64 flex-col gap-1 overflow-y-auto">
              {indexedDocuments.length === 0 ? (
                <p className="rounded-lg bg-surface-container px-3 py-2 text-body-sm text-on-surface-variant">
                  Aucun document indexé pour le moment.
                </p>
              ) : (
                indexedDocuments.map((document) => (
                  <label
                    key={document.id}
                    className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 text-body-sm text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface"
                  >
                    <input
                      type="checkbox"
                      checked={documentDraft.includes(document.id)}
                      onChange={(event) => {
                        setDocumentDraft((current) =>
                          event.target.checked
                            ? [...current, document.id]
                            : current.filter((id) => id !== document.id),
                        );
                      }}
                      className="h-3.5 w-3.5 rounded border-outline-variant bg-surface-container-lowest accent-primary-container"
                    />
                    <span className="truncate" title={documentLabel(document)}>
                      {document.filename}
                    </span>
                  </label>
                ))
              )}
            </div>

            <div className="mt-space-md flex items-center justify-between gap-2 border-t border-outline-variant/50 pt-space-sm">
              <button
                type="button"
                onClick={() => {
                  setDocumentDraft([]);
                  applyDocumentFilter([]);
                }}
                className="text-label-md text-on-surface-variant transition-colors hover:text-on-surface"
              >
                Réinitialiser
              </button>
              <button
                type="button"
                onClick={() => applyDocumentFilter(documentDraft)}
                className="flex h-8 items-center gap-1.5 rounded-lg bg-primary-container px-3 text-body-sm font-medium text-on-primary-container transition-colors hover:bg-primary-container/90"
              >
                {documentDraft.length === 0 ? (
                  <>
                    <Check size={14} strokeWidth={2} />
                    Tout le corpus
                  </>
                ) : (
                  "Appliquer"
                )}
              </button>
            </div>
          </div>
        </>
      )}

      <ConfirmDialog
        open={deleteOpen}
        title="Supprimer cette conversation ?"
        description="Les messages, réponses et citations associés seront définitivement supprimés. Les documents indexés ne sont pas affectés."
        confirmLabel="Supprimer"
        busy={deleting}
        onConfirm={() => void confirmDeleteConversation()}
        onClose={() => setDeleteOpen(false)}
      />
    </div>
  );
}

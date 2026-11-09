import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Files,
  FolderOpen,
  Loader2,
  RefreshCw,
  Search,
  Upload,
  X,
} from "lucide-react";

import { deleteDocument, uploadDocument } from "@/api/client";
import { ApiError } from "@/api/client";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { DocumentRow } from "@/components/DocumentRow";
import { EmptyState } from "@/components/EmptyState";
import { ErrorBanner } from "@/components/ErrorBanner";
import { SidebarTrigger } from "@/components/SidebarTrigger";
import { ThemeToggle } from "@/components/ThemeToggle";
import { UploadDropzone } from "@/components/UploadDropzone";
import { useAppData } from "@/context/AppDataContext";
import { useTheme } from "@/hooks/useTheme";
import { cn } from "@/lib/cn";
import { fileKind, formatBytes, totalIndexedSize } from "@/lib/format";
import type { DocumentRecord, DocumentStatus } from "@/types";

const ACCEPTED_EXTENSIONS = new Set(["pdf", "txt", "md", "docx", "pptx"]);
const MAX_FILE_SIZE = 20 * 1024 * 1024;

type FormatFilter = "all" | "PDF" | "DOCX" | "PPTX" | "MD" | "TXT";
type StatusFilter = "all" | DocumentStatus;

interface UploadItem {
  id: string;
  name: string;
  state: "uploading" | "done" | "error";
  error?: string;
}

function sortUploads(documents: DocumentRecord[], newestFirst: boolean): DocumentRecord[] {
  return [...documents].sort((left, right) => {
    const delta =
      new Date(left.created_at).getTime() - new Date(right.created_at).getTime();
    return newestFirst ? -delta : delta;
  });
}

export function DocumentsPage() {
  const navigate = useNavigate();
  const {
    documents,
    documentsLoading,
    error: dataError,
    clearError,
    refreshDocuments,
  } = useAppData();
  const { theme, toggleTheme } = useTheme();

  const [query, setQuery] = useState("");
  const [formatFilter, setFormatFilter] = useState<FormatFilter>("all");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [newestFirst, setNewestFirst] = useState(true);
  const [uploads, setUploads] = useState<UploadItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [documentToDelete, setDocumentToDelete] = useState<DocumentRecord | null>(null);
  const [deleting, setDeleting] = useState(false);
  const importInputRef = useRef<HTMLInputElement>(null);

  const hasPending = documents.some((document) => document.status === "pending");

  useEffect(() => {
    if (!hasPending) return;
    const interval = window.setInterval(() => {
      void refreshDocuments();
    }, 3000);
    return () => window.clearInterval(interval);
  }, [hasPending, refreshDocuments]);

  const filteredDocuments = useMemo(() => {
    const needle = query.trim().toLocaleLowerCase("fr");
    const filtered = documents.filter((document) => {
      const matchesQuery =
        !needle || document.filename.toLocaleLowerCase("fr").includes(needle);
      const matchesFormat =
        formatFilter === "all" || fileKind(document.filename) === formatFilter;
      const matchesStatus =
        statusFilter === "all" || document.status === statusFilter;
      return matchesQuery && matchesFormat && matchesStatus;
    });
    return sortUploads(filtered, newestFirst);
  }, [documents, formatFilter, newestFirst, query, statusFilter]);

  const indexedCount = documents.filter((document) => document.status === "indexed").length;
  const pendingCount = documents.filter((document) => document.status === "pending").length;
  const failedCount = documents.filter((document) => document.status === "failed").length;
  const indexRate =
    documents.length > 0 ? Math.round((indexedCount / documents.length) * 100) : 0;
  const activeUploads = uploads.filter((upload) => upload.state === "uploading").length;

  const handleUploads = async (files: File[]) => {
    setError(null);

    for (const file of files) {
      const extension = file.name.split(".").pop()?.toLowerCase() ?? "";
      const uploadId = `${file.name}-${Date.now()}-${Math.random().toString(16).slice(2)}`;

      if (!ACCEPTED_EXTENSIONS.has(extension)) {
        setUploads((current) => [
          ...current,
          {
            id: uploadId,
            name: file.name,
            state: "error",
            error: "Format non autorisé (PDF, TXT, MD, DOCX, PPTX).",
          },
        ]);
        continue;
      }
      if (file.size > MAX_FILE_SIZE) {
        setUploads((current) => [
          ...current,
          {
            id: uploadId,
            name: file.name,
            state: "error",
            error: "Taille dépassée (20 Mo maximum).",
          },
        ]);
        continue;
      }
      if (file.size === 0) {
        setUploads((current) => [
          ...current,
          {
            id: uploadId,
            name: file.name,
            state: "error",
            error: "Le fichier est vide.",
          },
        ]);
        continue;
      }

      setUploads((current) => [
        ...current,
        { id: uploadId, name: file.name, state: "uploading" },
      ]);

      try {
        await uploadDocument(file);
        setUploads((current) =>
          current.map((upload) =>
            upload.id === uploadId ? { ...upload, state: "done" } : upload,
          ),
        );
        await refreshDocuments();
      } catch (uploadError) {
        setUploads((current) =>
          current.map((upload) =>
            upload.id === uploadId
              ? {
                  ...upload,
                  state: "error",
                  error:
                    uploadError instanceof ApiError
                      ? uploadError.message
                      : "L'import a échoué.",
                }
              : upload,
          ),
        );
      }
    }
  };

  const refreshIndex = async () => {
    setRefreshing(true);
    try {
      await refreshDocuments();
    } finally {
      setRefreshing(false);
    }
  };

  const confirmDelete = async () => {
    if (!documentToDelete) return;
    setDeleting(true);
    try {
      await deleteDocument(documentToDelete.id);
      setDocumentToDelete(null);
      await refreshDocuments();
    } catch (deleteError) {
      setError(
        deleteError instanceof ApiError
          ? deleteError.message
          : "La suppression du document a échoué.",
      );
    } finally {
      setDeleting(false);
    }
  };

  const visibleError = error ?? dataError;

  return (
    <div className="min-h-screen bg-surface">
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-outline-variant/50 bg-surface/80 px-3 backdrop-blur-xl sm:px-4 lg:px-6">
        <div className="flex min-w-0 items-center gap-2">
          <SidebarTrigger />
          <div className="min-w-0">
            <h1 className="truncate text-body-sm font-semibold text-on-surface sm:text-headline-sm">
              Mes documents
            </h1>
            <p className="hidden truncate font-mono text-label-sm text-outline md:block">
              Indexation vectorielle locale · pgvector
            </p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <ThemeToggle theme={theme} onToggle={toggleTheme} />
          <button
            type="button"
            onClick={() => void refreshIndex()}
            disabled={refreshing}
            className="flex h-8 items-center gap-1.5 rounded-lg border border-outline-variant/60 bg-surface-container-low px-2.5 text-label-md text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface disabled:opacity-60"
            title="Actualiser l'index"
          >
            <RefreshCw
              size={15}
              strokeWidth={1.5}
              className={cn(refreshing && "animate-spin")}
            />
            <span className="hidden sm:inline">Actualiser l'index</span>
          </button>
          <button
            type="button"
            onClick={() => importInputRef.current?.click()}
            className="flex h-8 items-center gap-1.5 rounded-lg bg-primary-container px-3 text-body-sm font-medium text-on-primary-container shadow-subtle transition-colors hover:bg-primary-container/90"
          >
            <Upload size={15} strokeWidth={1.5} />
            <span className="hidden sm:inline">Importer des documents</span>
            <span className="sm:hidden">Importer</span>
          </button>
          <input
            ref={importInputRef}
            type="file"
            className="sr-only"
            accept=".pdf,.txt,.md,.docx,.pptx"
            multiple
            onChange={(event) => {
              void handleUploads(Array.from(event.target.files ?? []));
              event.target.value = "";
            }}
          />
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-[1440px] flex-col gap-space-lg px-space-md py-space-lg sm:px-space-lg lg:px-space-xl">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="font-mono text-label-sm uppercase tracking-[0.16em] text-primary">
              Corpus documentaire
            </p>
            <h2 className="mt-1 text-headline-xl-mobile text-on-surface lg:text-headline-xl">
              Base de connaissances
            </h2>
            <p className="mt-1 text-body-md text-on-surface-variant">
              {documents.length} fichier{documents.length > 1 ? "s" : ""} actif
              {documents.length > 1 ? "s" : ""} · {totalIndexedSize(documents)} indexés
              {failedCount > 0 ? ` · ${failedCount} en échec` : ""}
            </p>
          </div>
          {pendingCount > 0 && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-warning/10 px-3 py-1.5 font-mono text-label-sm text-warning">
              <Loader2 size={13} strokeWidth={2} className="animate-spin" />
              {pendingCount} indexation{pendingCount > 1 ? "s" : ""} en cours
            </span>
          )}
        </div>

        {visibleError && (
          <ErrorBanner
            message={visibleError}
            onDismiss={() => {
              setError(null);
              clearError();
            }}
          />
        )}

        <div className="grid gap-space-md sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-xl border border-outline-variant/60 bg-surface-container-low p-space-md shadow-subtle">
            <div className="flex items-center justify-between">
              <span className="font-mono text-label-sm uppercase tracking-wider text-outline">
                Fichiers
              </span>
              <Files size={17} strokeWidth={1.5} className="text-primary" />
            </div>
            <p className="mt-3 text-headline-lg text-on-surface">{documents.length}</p>
            <p className="mt-0.5 text-body-sm text-on-surface-variant">
              {indexedCount} prêt{indexedCount > 1 ? "s" : ""} pour la recherche
            </p>
          </div>
          <div className="rounded-xl border border-outline-variant/60 bg-surface-container-low p-space-md shadow-subtle">
            <div className="flex items-center justify-between">
              <span className="font-mono text-label-sm uppercase tracking-wider text-outline">
                Taux d'indexation
              </span>
              <CheckCircle2 size={17} strokeWidth={1.5} className="text-success" />
            </div>
            <p className="mt-3 text-headline-lg text-on-surface">{indexRate}%</p>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-surface-container-high">
              <div
                className="h-full rounded-full bg-success transition-all"
                style={{ width: `${indexRate}%` }}
              />
            </div>
          </div>
          <div className="rounded-xl border border-outline-variant/60 bg-surface-container-low p-space-md shadow-subtle">
            <div className="flex items-center justify-between">
              <span className="font-mono text-label-sm uppercase tracking-wider text-outline">
                En attente
              </span>
              <Loader2
                size={17}
                strokeWidth={1.5}
                className={cn("text-warning", pendingCount > 0 && "animate-spin")}
              />
            </div>
            <p className="mt-3 text-headline-lg text-on-surface">{pendingCount}</p>
            <p className="mt-0.5 text-body-sm text-on-surface-variant">
              {pendingCount > 0
                ? "Rafraîchissement automatique"
                : "Aucune tâche en cours"}
            </p>
          </div>
          <div className="rounded-xl border border-outline-variant/60 bg-surface-container-low p-space-md shadow-subtle">
            <div className="flex items-center justify-between">
              <span className="font-mono text-label-sm uppercase tracking-wider text-outline">
                Volume indexé
              </span>
              <FolderOpen size={17} strokeWidth={1.5} className="text-secondary" />
            </div>
            <p className="mt-3 text-headline-lg text-on-surface">
              {totalIndexedSize(documents)}
            </p>
            <p className="mt-0.5 text-body-sm text-on-surface-variant">
              Embeddings locaux · aucune donnée envoyée
            </p>
          </div>
        </div>

        <UploadDropzone onFiles={(files) => void handleUploads(files)} />

        {uploads.length > 0 && (
          <section
            className="flex flex-col gap-2 rounded-xl border border-outline-variant/60 bg-surface-container-low p-space-md"
            aria-live="polite"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-body-sm font-semibold text-on-surface">
                Imports récents
              </h3>
              <button
                type="button"
                onClick={() => setUploads([])}
                className="flex items-center gap-1 font-mono text-label-sm text-outline transition-colors hover:text-on-surface"
              >
                <X size={13} strokeWidth={1.5} />
                Effacer
              </button>
            </div>
            {uploads.map((upload) => (
              <div
                key={upload.id}
                className="flex items-center gap-3 rounded-lg bg-surface-container px-3 py-2"
              >
                <div
                  className={cn(
                    "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg",
                    upload.state === "uploading" && "text-warning",
                    upload.state === "done" && "text-success",
                    upload.state === "error" && "text-danger",
                  )}
                >
                  {upload.state === "uploading" && (
                    <Loader2 size={16} strokeWidth={1.5} className="animate-spin" />
                  )}
                  {upload.state === "done" && <Check size={16} strokeWidth={2} />}
                  {upload.state === "error" && <AlertCircle size={16} strokeWidth={1.5} />}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate text-body-sm text-on-surface">
                      {upload.name}
                    </span>
                    <span className="shrink-0 font-mono text-label-sm text-outline">
                      {upload.state === "uploading" && "Envoi et indexation…"}
                      {upload.state === "done" && "Importé"}
                      {upload.state === "error" && "Échec"}
                    </span>
                  </div>
                  {upload.state === "uploading" && (
                    <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-surface-container-high">
                      <div className="h-full w-1/2 animate-pulse rounded-full bg-warning" />
                    </div>
                  )}
                  {upload.state === "error" && (
                    <p className="mt-0.5 text-label-sm text-danger">{upload.error}</p>
                  )}
                </div>
              </div>
            ))}
          </section>
        )}

        {documents.length === 0 && !documentsLoading ? (
          <EmptyState
            icon={<Files size={22} strokeWidth={1.5} />}
            title="Votre corpus est vide"
            description="Glissez un PDF, TXT, Markdown, DOCX ou PPTX dans la zone ci-dessus. L'indexation vectorielle démarre automatiquement et le statut se met à jour en direct."
            action={
              <button
                type="button"
                onClick={() => importInputRef.current?.click()}
                className="flex h-9 items-center gap-2 rounded-lg bg-primary-container px-4 text-body-sm font-medium text-on-primary-container transition-colors hover:bg-primary-container/90"
              >
                <Upload size={16} strokeWidth={1.5} />
                Importer mon premier document
              </button>
            }
          />
        ) : (
          <section className="flex flex-col gap-space-md">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="relative min-w-0 flex-1 sm:max-w-xs">
                <Search
                  size={15}
                  strokeWidth={1.5}
                  className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-outline"
                />
                <input
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Rechercher un fichier…"
                  className="input-base pl-9"
                  aria-label="Rechercher un document"
                />
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={formatFilter}
                  onChange={(event) =>
                    setFormatFilter(event.target.value as FormatFilter)
                  }
                  className="h-9 rounded-lg border border-outline-variant/60 bg-surface-container-low px-3 text-body-sm text-on-surface focus:border-primary-container focus:outline-none"
                  aria-label="Filtrer par format"
                >
                  <option value="all">Tous les formats</option>
                  <option value="PDF">PDF</option>
                  <option value="DOCX">DOCX</option>
                  <option value="PPTX">PPTX</option>
                  <option value="MD">Markdown</option>
                  <option value="TXT">Texte brut</option>
                </select>
                <select
                  value={statusFilter}
                  onChange={(event) =>
                    setStatusFilter(event.target.value as StatusFilter)
                  }
                  className="h-9 rounded-lg border border-outline-variant/60 bg-surface-container-low px-3 text-body-sm text-on-surface focus:border-primary-container focus:outline-none"
                  aria-label="Filtrer par statut"
                >
                  <option value="all">Tous les statuts</option>
                  <option value="indexed">Indexé</option>
                  <option value="pending">En cours</option>
                  <option value="failed">Échec</option>
                </select>
                <button
                  type="button"
                  onClick={() => setNewestFirst((current) => !current)}
                  className="flex h-9 items-center gap-1.5 rounded-lg border border-outline-variant/60 bg-surface-container-low px-3 text-body-sm text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface"
                  title="Changer l'ordre de tri"
                >
                  <RefreshCw size={14} strokeWidth={1.5} />
                  {newestFirst ? "Récent" : "Ancien"}
                </button>
              </div>
            </div>

            <div className="overflow-hidden rounded-2xl border border-outline-variant/60 bg-surface-container-low shadow-subtle">
              <div className="overflow-x-auto">
                <table className="w-full min-w-[820px] border-collapse text-left">
                  <thead>
                    <tr className="bg-surface-container/60 font-mono text-label-sm uppercase tracking-wider text-outline">
                      <th className="px-4 py-3 font-medium">Nom du fichier</th>
                      <th className="px-4 py-3 font-medium">Format</th>
                      <th className="px-4 py-3 font-medium">Taille</th>
                      <th className="px-4 py-3 font-medium">Date d'import</th>
                      <th className="px-4 py-3 font-medium">Statut RAG</th>
                      <th className="px-4 py-3 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-outline-variant/40 text-body-sm">
                    {filteredDocuments.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="px-4 py-12 text-center">
                          <Search
                            size={22}
                            strokeWidth={1.5}
                            className="mx-auto text-outline"
                          />
                          <p className="mt-2 text-body-sm text-on-surface">
                            Aucun document ne correspond aux filtres.
                          </p>
                          <button
                            type="button"
                            onClick={() => {
                              setQuery("");
                              setFormatFilter("all");
                              setStatusFilter("all");
                            }}
                            className="mt-2 font-mono text-label-sm text-primary underline decoration-primary/40 underline-offset-2"
                          >
                            Réinitialiser les filtres
                          </button>
                        </td>
                      </tr>
                    ) : (
                      filteredDocuments.map((document) => (
                        <DocumentRow
                          key={document.id}
                          document={document}
                          onChat={(selected) =>
                            navigate(`/chat?document=${selected.id}`)
                          }
                          onDelete={setDocumentToDelete}
                        />
                      ))
                    )}
                  </tbody>
                </table>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-outline-variant/40 bg-surface-container/40 px-4 py-2.5 font-mono text-label-sm text-outline">
                <span>
                  {filteredDocuments.length} sur {documents.length} document
                  {documents.length > 1 ? "s" : ""}
                </span>
                <span className="flex items-center gap-2">
                  {activeUploads > 0 || pendingCount > 0 ? (
                    <>
                      <Loader2 size={12} strokeWidth={2} className="animate-spin" />
                      {activeUploads + pendingCount} indexation
                      {activeUploads + pendingCount > 1 ? "s" : ""} en cours
                    </>
                  ) : (
                    <>
                      <CheckCircle2 size={12} strokeWidth={1.5} className="text-success" />
                      Index pgvector synchronisé
                    </>
                  )}
                </span>
              </div>
            </div>
          </section>
        )}

        {documentsLoading && documents.length === 0 && (
          <div className="flex items-center justify-center gap-2 rounded-xl border border-outline-variant/60 bg-surface-container-low py-12 font-mono text-label-sm text-outline">
            <Loader2 size={15} strokeWidth={1.5} className="animate-spin" />
            Chargement du corpus…
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 pb-space-md font-mono text-label-sm text-outline">
          <span className="flex flex-wrap items-center gap-3">
            <span className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-success" />
              Indexé
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-warning" />
              En attente
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-danger" />
              Échec
            </span>
            <span className="hidden sm:inline">
              · statuts rafraîchis automatiquement
            </span>
          </span>
          <span>{formatBytes(documents.reduce((sum, document) => sum + document.size, 0))} au total</span>
        </div>
      </main>

      <ConfirmDialog
        open={documentToDelete !== null}
        title="Supprimer ce document ?"
        description={
          documentToDelete
            ? `« ${documentToDelete.filename} » et tous ses fragments vectorisés seront supprimés. Cette action est irréversible.`
            : ""
        }
        confirmLabel="Supprimer le document"
        busy={deleting}
        onConfirm={() => void confirmDelete()}
        onClose={() => setDocumentToDelete(null)}
      />
    </div>
  );
}

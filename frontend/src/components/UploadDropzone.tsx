import { useRef, useState } from "react";
import { FileUp, UploadCloud } from "lucide-react";

import { cn } from "@/lib/cn";

interface UploadDropzoneProps {
  onFiles: (files: File[]) => void;
  disabled?: boolean;
}

const ACCEPTED_EXTENSIONS = ".pdf,.txt,.md,.docx,.pptx";

export function UploadDropzone({ onFiles, disabled = false }: UploadDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const submitFiles = (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    onFiles(Array.from(fileList));
  };

  return (
    <div
      className={cn(
        "relative flex flex-col items-center justify-center rounded-2xl border border-dashed px-space-lg py-space-xl text-center transition-colors",
        dragging
          ? "border-primary-container bg-primary-container/10"
          : "border-outline-variant/70 bg-surface-container-low hover:border-primary-container/60",
        disabled && "pointer-events-none opacity-60",
      )}
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
          setDragging(false);
        }
      }}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        submitFiles(event.dataTransfer.files);
      }}
    >
      <div className="mb-space-md flex h-14 w-14 items-center justify-center rounded-2xl bg-primary-container/10 text-primary-container">
        <UploadCloud size={28} strokeWidth={1.5} />
      </div>
      <h2 className="text-headline-md text-on-surface">
        Glissez vos fichiers ici ou parcourez votre ordinateur
      </h2>
      <p className="mt-1 max-w-lg text-body-sm text-on-surface-variant">
        PDF, TXT, Markdown, DOCX et PPTX. L'indexation vectorielle démarre automatiquement
        après l'import.
      </p>
      <div className="mt-space-md flex flex-wrap items-center justify-center gap-space-sm font-mono text-label-sm text-outline">
        <span className="rounded-full bg-surface-container px-2.5 py-1">PDF · TXT · MD · DOCX · PPTX</span>
        <span className="rounded-full bg-surface-container px-2.5 py-1">20 Mo max</span>
        <span className="rounded-full bg-surface-container px-2.5 py-1">Embeddings locaux</span>
      </div>
      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        className="mt-space-lg inline-flex h-9 items-center gap-2 rounded-lg bg-primary-container px-4 text-body-sm font-medium text-on-primary-container shadow-subtle transition-colors hover:bg-primary-container/90"
      >
        <FileUp size={16} strokeWidth={1.5} />
        Importer des documents
      </button>
      <input
        ref={inputRef}
        type="file"
        className="sr-only"
        accept={ACCEPTED_EXTENSIONS}
        multiple
        onChange={(event) => {
          submitFiles(event.target.files);
          event.target.value = "";
        }}
      />
    </div>
  );
}

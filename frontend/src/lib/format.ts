import type { DocumentRecord } from "@/types";

const dateFormatter = new Intl.DateTimeFormat("fr-FR", {
  day: "2-digit",
  month: "short",
  year: "numeric",
});

const timeFormatter = new Intl.DateTimeFormat("fr-FR", {
  hour: "2-digit",
  minute: "2-digit",
});

export function formatBytes(size: number): string {
  if (size < 1024) return `${size} o`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(size < 10 * 1024 ? 1 : 0)} Ko`;
  return `${(size / (1024 * 1024)).toFixed(1)} Mo`;
}

export function formatDate(value: string): string {
  return dateFormatter.format(new Date(value));
}

export function formatTime(value: string): string {
  return timeFormatter.format(new Date(value));
}

export function fileExtension(filename: string): string {
  const extension = filename.split(".").pop();
  return extension ? extension.toUpperCase() : "—";
}

export function fileKind(filename: string): string {
  const extension = filename.split(".").pop()?.toLowerCase();
  switch (extension) {
    case "pdf":
      return "PDF";
    case "docx":
      return "DOCX";
    case "pptx":
      return "PPTX";
    case "md":
      return "MD";
    case "txt":
      return "TXT";
    default:
      return "FICHIER";
  }
}

export function formatScore(score: number): string {
  const normalized = score > 1 ? score / 100 : score;
  return `${Math.round(normalized * 100)}%`;
}

export function totalIndexedSize(documents: DocumentRecord[]): string {
  const total = documents
    .filter((document) => document.status === "indexed")
    .reduce((sum, document) => sum + document.size, 0);
  return formatBytes(total);
}

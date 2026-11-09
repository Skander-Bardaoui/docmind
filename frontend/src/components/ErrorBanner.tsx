import { AlertTriangle, X } from "lucide-react";

interface ErrorBannerProps {
  message: string;
  onDismiss?: () => void;
}

export function ErrorBanner({ message, onDismiss }: ErrorBannerProps) {
  return (
    <div
      role="alert"
      className="flex items-start gap-space-sm rounded-xl border border-error-container/40 bg-error-container/10 px-space-md py-space-sm text-body-sm text-error"
    >
      <AlertTriangle size={16} strokeWidth={1.5} className="mt-0.5 shrink-0" />
      <p className="min-w-0 flex-1">{message}</p>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="rounded p-0.5 text-error/80 transition-colors hover:bg-error-container/20 hover:text-error"
          aria-label="Masquer l'erreur"
        >
          <X size={15} strokeWidth={1.5} />
        </button>
      )}
    </div>
  );
}

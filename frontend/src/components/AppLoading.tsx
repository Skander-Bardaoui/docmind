import { Loader2 } from "lucide-react";

import { LogoMark } from "@/components/Logo";

export function AppLoading({ label = "Ouverture de votre espace…" }: { label?: string }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-space-md bg-surface">
      <div className="relative flex h-14 w-14 items-center justify-center">
        <LogoMark size={56} />
        <Loader2
          size={64}
          strokeWidth={1}
          className="absolute -inset-2.5 animate-spin text-primary-container/40"
        />
      </div>
      <p className="font-mono text-label-sm uppercase tracking-[0.18em] text-on-surface-variant">
        {label}
      </p>
    </div>
  );
}

import { Moon, Sun } from "lucide-react";

import { cn } from "@/lib/cn";
import type { Theme } from "@/hooks/useTheme";

interface ThemeToggleProps {
  theme: Theme;
  onToggle: () => void;
  className?: string;
}

export function ThemeToggle({ theme, onToggle, className }: ThemeToggleProps) {
  const dark = theme === "dark";

  return (
    <button
      type="button"
      onClick={onToggle}
      className={cn(
        "inline-flex h-8 items-center gap-2 rounded-lg border border-outline-variant/60 bg-surface-container-low px-2.5 text-label-md text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface",
        className,
      )}
      title={dark ? "Activer le thème clair" : "Activer le thème sombre"}
      aria-label={dark ? "Activer le thème clair" : "Activer le thème sombre"}
    >
      {dark ? <Moon size={15} strokeWidth={1.5} /> : <Sun size={15} strokeWidth={1.5} />}
      <span className="hidden sm:inline">{dark ? "Sombre" : "Clair"}</span>
    </button>
  );
}

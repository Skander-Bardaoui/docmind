import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  Database,
  Eye,
  EyeOff,
  FileText,
  Loader2,
  LockKeyhole,
  Mail,
  ShieldCheck,
} from "lucide-react";

import { ApiError } from "@/api/client";
import { AppLoading } from "@/components/AppLoading";
import { LogoMark } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/hooks/useTheme";
import { cn } from "@/lib/cn";

type AuthMode = "login" | "register";

function safeRedirect(value: unknown): string {
  if (
    typeof value === "string" &&
    value.startsWith("/") &&
    !value.startsWith("/login") &&
    !value.startsWith("/register")
  ) {
    return value;
  }
  return "/chat";
}

export function AuthPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, initializing, login, register } = useAuth();
  const { theme, toggleTheme } = useTheme();

  const mode: AuthMode = location.pathname === "/register" ? "register" : "login";
  const from = safeRedirect(
    (location.state as { from?: unknown } | null)?.from,
  );

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (initializing) return <AppLoading label="Vérification de la session…" />;
  if (user) return <Navigate to={from} replace />;

  const switchMode = (next: AuthMode) => {
    setError(null);
    setPassword("");
    setConfirmation("");
    navigate(next === "login" ? "/login" : "/register", {
      replace: true,
      state: from !== "/chat" ? { from } : undefined,
    });
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (mode === "register" && password !== confirmation) {
      setError("Les deux mots de passe ne correspondent pas.");
      return;
    }

    setBusy(true);
    try {
      if (mode === "login") {
        await login(email.trim(), password);
      } else {
        await register(email.trim(), password);
      }
    } catch (requestError) {
      setError(
        requestError instanceof ApiError
          ? requestError.message
          : "Une erreur inattendue est survenue. Réessayez.",
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen w-full bg-surface">
      <aside className="relative hidden w-1/2 flex-col justify-between overflow-hidden border-r border-outline-variant/40 bg-gradient-to-br from-surface-container-lowest via-surface-dim to-surface-container-low p-12 text-on-surface lg:flex xl:p-16">
        <div className="pointer-events-none absolute -left-32 -top-32 h-96 w-96 rounded-full bg-primary-container/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 right-0 h-80 w-80 rounded-full bg-secondary-container/15 blur-3xl" />

        <div className="relative z-10 flex items-center justify-between">
          <div className="flex items-center gap-space-sm">
            <LogoMark size={40} />
            <div className="flex flex-col">
              <span className="text-headline-md tracking-tight">
                Doc
                <span className="bg-gradient-to-r from-primary-container to-secondary bg-clip-text text-transparent">
                  Mind
                </span>
              </span>
              <span className="font-mono text-label-sm uppercase tracking-[0.18em] text-secondary">
                Enterprise RAG Engine
              </span>
            </div>
          </div>
          <span className="inline-flex items-center gap-2 rounded-full border border-outline-variant/50 bg-surface-container-high/80 px-3 py-1 backdrop-blur-md">
            <span className="h-2 w-2 rounded-full bg-secondary motion-safe:animate-pulse" />
            <span className="font-mono text-label-sm text-on-surface-variant">
              Index pgvector · Live
            </span>
          </span>
        </div>

        <div className="relative z-10 my-10">
          <div className="relative mx-auto w-full max-w-lg rounded-xl border border-outline-variant/40 bg-surface-container/60 p-5 shadow-float backdrop-blur-xl">
            <div className="pointer-events-none absolute bottom-24 left-11 top-20 w-px bg-gradient-to-b from-primary-container/60 via-primary-container/20 to-secondary/60" />

            <div className="relative flex flex-col gap-5">
              <div className="flex items-center justify-between gap-3 rounded-lg border border-outline-variant/40 bg-surface-container-high/90 p-3">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-danger/15 text-danger">
                    <FileText size={18} strokeWidth={1.5} />
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-body-sm font-medium text-on-surface">
                      Politique_Q3_2024.pdf
                    </p>
                    <p className="font-mono text-label-sm text-on-surface-variant">
                      1 428 chunks · 768 dim
                    </p>
                  </div>
                </div>
                <span className="shrink-0 rounded-full bg-secondary-container/15 px-2 py-0.5 font-mono text-label-sm text-secondary">
                  100 % vectorisé
                </span>
              </div>

              <div className="relative flex items-center gap-3 rounded-lg border border-primary-container/30 bg-primary-container/15 p-3 shadow-subtle">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-container text-white">
                  <Database size={16} strokeWidth={1.5} />
                </span>
                <div className="flex flex-col">
                  <span className="font-mono text-label-sm uppercase tracking-wider text-primary">
                    Embeddings e5-base
                  </span>
                  <span className="font-mono text-label-sm text-on-surface-variant">
                    similarité cosinus · 768 dimensions
                  </span>
                </div>
              </div>

              <div className="flex items-center justify-between gap-3 rounded-lg border border-outline-variant/40 bg-surface-container-high/90 p-3">
                <div className="flex min-w-0 items-center gap-3">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary-container/20 text-primary">
                    <FileText size={18} strokeWidth={1.5} />
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-body-sm font-medium text-on-surface">
                      Audit_Sécurité_SOC2.docx
                    </p>
                    <p className="font-mono text-label-sm text-on-surface-variant">
                      Section 4.1 · Rétention
                    </p>
                  </div>
                </div>
                <span className="shrink-0 items-center gap-1 rounded-full border border-outline-variant/50 px-2 py-0.5 font-mono text-label-sm text-on-surface-variant">
                  Local
                </span>
              </div>

              <div className="rounded-lg border border-outline-variant/40 bg-surface-container/90 p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-2 font-mono text-label-sm uppercase tracking-wider text-secondary">
                    <ShieldCheck size={14} strokeWidth={1.5} />
                    Synthèse RAG validée
                  </span>
                  <span className="font-mono text-label-sm text-outline">210 ms</span>
                </div>
                <p className="mt-2 text-body-sm leading-relaxed text-on-surface-variant">
                  « Les données résiduelles sont purgées sous un délai de 72 heures
                  après résiliation définitive du contrat. »
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <span className="rounded border border-outline-variant/50 px-2 py-0.5 font-mono text-label-sm text-on-surface-variant">
                    Réf. doc #2
                  </span>
                  <span className="rounded border border-outline-variant/50 px-2 py-0.5 font-mono text-label-sm text-on-surface-variant">
                    Audit_SOC2.docx · page 38
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="relative z-10">
          <h2 className="max-w-lg text-headline-xl text-on-surface">
            L'IA qui cite ses sources avec certitude.
          </h2>
          <p className="mt-3 max-w-lg text-body-md text-on-surface-variant">
            Interrogez vos documents d'entreprise sans hallucination. Chaque réponse
            est ancrée dans les passages indexés, avec fichier, page et extrait
            vérifiables.
          </p>
          <div className="mt-space-lg flex flex-wrap gap-space-sm">
            {["Argon2", "JWT signé", "Embeddings locaux", "pgvector"].map((item) => (
              <span
                key={item}
                className="inline-flex items-center gap-1.5 rounded-full border border-outline-variant/50 bg-surface-container-low/60 px-3 py-1 font-mono text-label-sm text-on-surface-variant"
              >
                <span className="h-1.5 w-1.5 rounded-full bg-secondary" />
                {item}
              </span>
            ))}
          </div>
        </div>
      </aside>

      <main className="relative flex min-h-screen w-full flex-col justify-center bg-surface px-6 py-10 sm:px-10 lg:w-1/2 lg:px-16 xl:px-24">
        <div className="absolute right-4 top-4">
          <ThemeToggle theme={theme} onToggle={toggleTheme} />
        </div>

        <div className="mx-auto w-full max-w-md">
          <div className="mb-8 flex items-center gap-2 lg:hidden">
            <LogoMark size={36} />
            <div className="flex flex-col">
              <span className="text-headline-md tracking-tight text-on-surface">
                Doc
                <span className="bg-gradient-to-r from-primary-container to-secondary bg-clip-text text-transparent">
                  Mind
                </span>
              </span>
              <span className="font-mono text-label-sm uppercase tracking-[0.18em] text-secondary">
                Enterprise RAG Engine
              </span>
            </div>
          </div>

          <div className="mb-space-lg grid grid-cols-2 rounded-lg border border-outline-variant/50 bg-surface-container-low p-1">
            {(
              [
                { id: "login", label: "Connexion" },
                { id: "register", label: "Inscription" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => switchMode(tab.id)}
                aria-pressed={mode === tab.id}
                className={cn(
                  "h-9 rounded-md text-body-sm font-medium transition-colors",
                  mode === tab.id
                    ? "bg-surface-container-high text-on-surface shadow-subtle"
                    : "text-on-surface-variant hover:text-on-surface",
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="mb-space-sm flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-primary-container shadow-[0_0_12px_rgb(var(--primary-container))]" />
            <span className="font-mono text-label-sm uppercase tracking-[0.18em] text-outline">
              Espace sécurisé
            </span>
          </div>

          <h1 className="text-headline-xl-mobile text-on-surface sm:text-headline-xl">
            {mode === "login" ? "Connexion à votre espace" : "Créer votre espace"}
          </h1>
          <p className="mt-2 text-body-md text-on-surface-variant">
            {mode === "login"
              ? "Entrez vos identifiants pour accéder à vos connaissances indexées."
              : "Un compte suffit pour indexer vos documents et interroger votre corpus."}
          </p>

          <form onSubmit={(event) => void handleSubmit(event)} className="mt-space-lg">
            {error && (
              <div
                role="alert"
                className="mb-space-md flex items-start gap-2 rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-body-sm text-danger"
              >
                <AlertCircle size={16} strokeWidth={1.5} className="mt-0.5 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div className="mb-space-md flex flex-col gap-1.5">
              <label htmlFor="auth-email" className="text-body-sm font-medium text-on-surface">
                Adresse email professionnelle
              </label>
              <div className="relative">
                <Mail
                  size={16}
                  strokeWidth={1.5}
                  className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-outline"
                />
                <input
                  id="auth-email"
                  name="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="nom@entreprise.com"
                  className="h-11 w-full rounded-lg border border-outline-variant/70 bg-surface-container-lowest pl-10 pr-3 text-body-sm text-on-surface placeholder:text-outline focus:border-primary-container focus:outline-none focus:ring-1 focus:ring-primary-container"
                />
              </div>
            </div>

            <div className="mb-space-md flex flex-col gap-1.5">
              <label htmlFor="auth-password" className="text-body-sm font-medium text-on-surface">
                Mot de passe
              </label>
              <div className="relative">
                <LockKeyhole
                  size={16}
                  strokeWidth={1.5}
                  className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-outline"
                />
                <input
                  id="auth-password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  required
                  minLength={mode === "register" ? 8 : 1}
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder={mode === "register" ? "8 caractères minimum" : "••••••••••••"}
                  className="h-11 w-full rounded-lg border border-outline-variant/70 bg-surface-container-lowest pl-10 pr-11 text-body-sm text-on-surface placeholder:text-outline focus:border-primary-container focus:outline-none focus:ring-1 focus:ring-primary-container"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((current) => !current)}
                  className="absolute right-2 top-1/2 inline-flex h-7 w-7 -translate-y-1/2 items-center justify-center rounded text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface"
                  aria-label={showPassword ? "Masquer le mot de passe" : "Afficher le mot de passe"}
                >
                  {showPassword ? (
                    <EyeOff size={16} strokeWidth={1.5} />
                  ) : (
                    <Eye size={16} strokeWidth={1.5} />
                  )}
                </button>
              </div>
            </div>

            {mode === "register" && (
              <div className="mb-space-md flex flex-col gap-1.5">
                <label
                  htmlFor="auth-confirmation"
                  className="text-body-sm font-medium text-on-surface"
                >
                  Confirmer le mot de passe
                </label>
                <div className="relative">
                  <LockKeyhole
                    size={16}
                    strokeWidth={1.5}
                    className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-outline"
                  />
                  <input
                    id="auth-confirmation"
                    name="confirmation"
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={8}
                    autoComplete="new-password"
                    value={confirmation}
                    onChange={(event) => setConfirmation(event.target.value)}
                    placeholder="Répétez le mot de passe"
                    className="h-11 w-full rounded-lg border border-outline-variant/70 bg-surface-container-lowest pl-10 pr-3 text-body-sm text-on-surface placeholder:text-outline focus:border-primary-container focus:outline-none focus:ring-1 focus:ring-primary-container"
                  />
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              className="mt-space-sm flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary-container text-body-sm font-medium text-on-primary-container shadow-subtle transition-colors hover:bg-primary-container/90 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {busy ? (
                <Loader2 size={17} strokeWidth={1.5} className="animate-spin" />
              ) : (
                <>
                  {mode === "login" ? "Se connecter" : "Créer mon compte"}
                  <ArrowRight size={16} strokeWidth={1.5} />
                </>
              )}
            </button>
          </form>

          <p className="mt-space-md text-center text-body-sm text-on-surface-variant">
            {mode === "login" ? "Pas encore de compte ?" : "Vous avez déjà un compte ?"}{" "}
            <button
              type="button"
              onClick={() => switchMode(mode === "login" ? "register" : "login")}
              className="font-medium text-primary underline decoration-primary/30 underline-offset-2 hover:decoration-primary"
            >
              {mode === "login" ? "Créer un compte gratuitement" : "Se connecter"}
            </button>
          </p>

          <div className="mt-space-xl flex items-center justify-between gap-3 border-t border-outline-variant/50 pt-space-md font-mono text-label-sm text-outline">
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck size={13} strokeWidth={1.5} />
              Jeton signé · expiration 24 h
            </span>
            <span>DocMind API · v0.1.0</span>
          </div>
        </div>
      </main>
    </div>
  );
}

import {
  useEffect,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  CheckCircle2,
  Cpu,
  FileStack,
  FileText,
  Paperclip,
  PlayCircle,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  type LucideIcon,
} from "lucide-react";

import { Logo, LogoMark } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useAuth } from "@/context/AuthContext";
import { useTheme, type Theme } from "@/hooks/useTheme";
import { cn } from "@/lib/cn";

const DEMOS = [
  {
    tab: "Télétravail",
    question: "Combien de jours de télétravail par semaine ?",
    answer: "Trois jours par semaine.",
    file: "politique_teletravail_2024.md",
    page: 1,
    match: "88 %",
  },
  {
    tab: "Sécurité",
    question: "Quand l'écran se verrouille-t-il ?",
    answer: "Après 5 minutes d'inactivité.",
    file: "charte_securite_informatique.md",
    page: 1,
    match: "73 %",
  },
  {
    tab: "PowerPoint",
    question: "Quel est le budget formation 2026 ?",
    answer: "120 000 euros.",
    file: "budget_2026.pptx",
    page: 2,
    match: "73 %",
  },
] as const;

const STEPS = [
  {
    icon: FileStack,
    title: "Importez",
    meta: "PDF · DOCX · PPTX · MD · TXT",
  },
  {
    icon: Cpu,
    title: "Indexez",
    meta: "768 dimensions · local",
  },
  {
    icon: Sparkles,
    title: "Demandez",
    meta: "Réponse citée · page exacte",
  },
] as const;

const STATS = [
  { value: 5, suffix: "", label: "formats" },
  { value: 768, suffix: "", label: "dimensions" },
  { value: 20, suffix: "", label: "candidats rerankés" },
  { value: 100, suffix: " %", label: "embeddings locaux" },
] as const;

const FORMATS = [
  "PDF",
  "DOCX",
  "PPTX",
  "Markdown",
  "TXT",
  "Recherche hybride",
  "RRF",
  "pgvector",
  "Rerank local",
  "Citations",
] as const;

const DARK_ASSETS = [
  "/landing/hero-dark.webp",
  "/landing/search-dark.webp",
  "/landing/security-dark.webp",
] as const;

const LIGHT_ASSETS = [
  "/landing/hero-light.webp",
  "/landing/search-light.webp",
  "/landing/security-light.webp",
] as const;

interface BentoItem {
  imageDark: string;
  imageLight: string;
  alt: string;
  eyebrow: string;
  title: string;
  meta: string;
  icon: LucideIcon;
  position: string;
}

const BENTO: BentoItem[] = [
  {
    imageDark: "/landing/search-dark.webp",
    imageLight: "/landing/search-light.webp",
    alt: "Flux lumineux traversant des couches de documents en verre",
    eyebrow: "Hybride",
    title: "Vecteurs + mots exacts.",
    meta: "Fusion RRF · rerank local",
    icon: Search,
    position: "object-center",
  },
  {
    imageDark: "/landing/security-dark.webp",
    imageLight: "/landing/security-light.webp",
    alt: "Documents protégés dans une capsule de verre lumineuse",
    eyebrow: "Privé",
    title: "Vos documents restent chez vous.",
    meta: "Embeddings locaux · pgvector",
    icon: ShieldCheck,
    position: "object-center",
  },
  {
    imageDark: "/landing/hero-dark.webp",
    imageLight: "/landing/hero-light.webp",
    alt: "Documents en verre reliés à une sphère de recherche lumineuse",
    eyebrow: "Sourcé",
    title: "Chaque réponse montre sa page.",
    meta: "Document · page · extrait",
    icon: FileText,
    position: "object-[68%_center]",
  },
];

function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(
    () =>
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );

  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(query.matches);
    query.addEventListener?.("change", update);
    return () => query.removeEventListener?.("change", update);
  }, []);

  return reduced;
}

function useInView<T extends HTMLElement>(rootMargin = "0px 0px -60px 0px") {
  const ref = useRef<T>(null);
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { threshold: 0.12, rootMargin },
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [rootMargin]);

  return { ref, visible };
}

function useCountUp(target: number, active: boolean, duration = 1200): number {
  const reduced = useReducedMotion();
  const [value, setValue] = useState(0);

  useEffect(() => {
    if (!active) return;
    if (reduced) {
      setValue(target);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / duration);
      setValue(Math.round(target * (1 - Math.pow(1 - progress, 3))));
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [active, duration, reduced, target]);

  return value;
}

function Reveal({
  children,
  className,
  delay = 0,
}: {
  children: ReactNode;
  className?: string;
  delay?: number;
}) {
  const { ref, visible } = useInView<HTMLDivElement>();
  return (
    <div
      ref={ref}
      className={cn("reveal", visible && "is-visible", className)}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  );
}

function Stat({ value, suffix, label }: { value: number; suffix: string; label: string }) {
  const { ref, visible } = useInView<HTMLDivElement>();
  const displayed = useCountUp(value, visible);
  return (
    <div ref={ref} className="bg-surface px-5 py-7 text-center sm:text-left">
      <p className="font-mono text-3xl font-semibold tracking-tight text-on-surface sm:text-4xl">
        {displayed}
        {suffix}
      </p>
      <p className="mt-1 text-body-sm text-on-surface-variant">{label}</p>
    </div>
  );
}

function Hero({
  primaryTo,
  primaryLabel,
  theme,
}: {
  primaryTo: string;
  primaryLabel: string;
  theme: Theme;
}) {
  const heroRef = useRef<HTMLElement>(null);
  const reduced = useReducedMotion();
  const heroImage =
    theme === "dark" ? "/landing/hero-dark.webp" : "/landing/hero-light.webp";

  const handlePointerMove = (event: ReactPointerEvent<HTMLElement>) => {
    if (reduced || event.pointerType !== "mouse") return;
    const bounds = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width - 0.5;
    const y = (event.clientY - bounds.top) / bounds.height - 0.5;
    const style = heroRef.current?.style;
    style?.setProperty("--shift-x", `${(-x * 22).toFixed(1)}px`);
    style?.setProperty("--shift-y", `${(-y * 16).toFixed(1)}px`);
    style?.setProperty("--mx", `${((x + 0.5) * 100).toFixed(1)}%`);
    style?.setProperty("--my", `${((y + 0.5) * 100).toFixed(1)}%`);
  };

  const resetPointer = () => {
    const style = heroRef.current?.style;
    style?.setProperty("--shift-x", "0px");
    style?.setProperty("--shift-y", "0px");
  };

  return (
    <section
      id="accueil"
      ref={heroRef}
      onPointerMove={handlePointerMove}
      onPointerLeave={resetPointer}
      className="hero relative isolate min-h-[100svh] overflow-hidden"
    >
      <div className="hero-bg pointer-events-none absolute inset-0 hidden lg:block" aria-hidden="true">
        <div className="hero-bg-parallax">
          <img
            src={heroImage}
            alt=""
            className="hero-bg-image"
          />
        </div>
        <div className="hero-bg-overlay" />
        <div className="hero-spotlight" />
        <div className="hero-scan" />
      </div>

      <div className="relative z-10 mx-auto flex min-h-[100svh] max-w-7xl flex-col justify-center px-5 pb-20 pt-28 sm:px-8">
        <div className="max-w-[700px]">
          <p className="hero-up inline-flex items-center gap-2 rounded-full border border-outline-variant/50 bg-surface/40 px-3 py-1.5 font-mono text-label-sm uppercase tracking-[0.18em] text-on-surface-variant backdrop-blur">
            <span className="relative flex h-1.5 w-1.5">
              <span className="landing-ping absolute inline-flex h-full w-full rounded-full bg-secondary opacity-75" />
              <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-secondary" />
            </span>
            RAG d'entreprise
          </p>

          <h1 className="hero-up hero-delay-1 mt-6 text-[clamp(2.9rem,6.2vw,5.2rem)] font-semibold leading-[0.98] tracking-[-0.055em] text-on-surface">
            Vos documents
            <span className="block">ont la réponse.</span>
            <span className="landing-gradient-text block">DocMind la trouve.</span>
          </h1>

          <p className="hero-up hero-delay-2 mt-6 max-w-md text-body-lg leading-7 text-on-surface-variant">
            Une question. Une réponse citée. La page exacte.
          </p>

          <div className="hero-up hero-delay-3 mt-8 flex flex-wrap items-center gap-3">
            <Link
              to={primaryTo}
              className="group inline-flex h-12 items-center gap-2 rounded-xl bg-primary-container px-5 text-body-sm font-medium text-on-primary-container shadow-[0_14px_40px_-14px_rgba(79,70,229,0.85)] transition-all duration-300 hover:-translate-y-0.5 hover:bg-primary-container/90"
            >
              {primaryLabel}
              <ArrowRight
                size={16}
                strokeWidth={1.9}
                className="transition-transform duration-300 group-hover:translate-x-1"
              />
            </Link>
            <a
              href="#demo"
              className="group inline-flex h-12 items-center gap-2 rounded-xl border border-outline-variant/60 bg-surface/35 px-5 text-body-sm font-medium text-on-surface backdrop-blur transition-all duration-300 hover:-translate-y-0.5 hover:bg-surface/60"
            >
              <PlayCircle
                size={17}
                strokeWidth={1.6}
                className="text-secondary transition-transform duration-300 group-hover:scale-110"
              />
              Voir la démo
            </a>
          </div>

          <div className="hero-up hero-delay-4 relative mt-10 overflow-hidden rounded-3xl border border-outline-variant/40 lg:hidden">
            <img
              src={heroImage}
              alt="Documents en verre reliés à une sphère de recherche lumineuse"
              className="h-[300px] w-full object-cover object-[66%_center]"
            />
            <div className="absolute inset-0 bg-gradient-to-t from-[#070b16]/85 via-transparent to-transparent" />
            <div className="absolute bottom-4 left-4 flex items-center gap-2 rounded-xl border border-white/15 bg-[#0e1323]/70 px-3 py-2 text-label-sm text-white backdrop-blur">
              <CheckCircle2 size={13} className="text-[#4fdbc8]" />
              Source vérifiée · p. 12
            </div>
          </div>
        </div>
      </div>

      <div className="hero-badge hero-badge-a hidden xl:flex">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/10 bg-white/10 text-[#4fdbc8]">
          <Search size={16} strokeWidth={1.7} />
        </span>
        <div>
          <p className="text-label-sm font-medium text-white">Recherche hybride</p>
          <p className="font-mono text-[10px] text-white/55">RRF · 0,94</p>
        </div>
      </div>

      <div className="hero-badge hero-badge-b hidden xl:flex">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/10 bg-white/10 text-[#4fdbc8]">
          <CheckCircle2 size={16} strokeWidth={1.7} />
        </span>
        <div>
          <p className="text-label-sm font-medium text-white">Source vérifiée</p>
          <p className="font-mono text-[10px] text-white/55">p. 12 · 88 %</p>
        </div>
      </div>

      <div className="hero-badge hero-badge-c hidden xl:flex">
        <Cpu size={14} className="text-[#4fdbc8]" strokeWidth={1.7} />
        <span className="font-mono text-label-sm text-white/80">Embeddings locaux</span>
      </div>

      <div className="pointer-events-none absolute bottom-7 left-1/2 hidden -translate-x-1/2 flex-col items-center gap-2 lg:flex">
        <span className="font-mono text-[9px] uppercase tracking-[0.35em] text-outline">
          Scroll
        </span>
        <span className="hero-scroll-line h-9 w-px bg-gradient-to-b from-outline to-transparent" />
      </div>
    </section>
  );
}

function DemoSection({ theme }: { theme: Theme }) {
  const [active, setActive] = useState(0);
  const [paused, setPaused] = useState(false);
  const [manual, setManual] = useState(false);
  const reduced = useReducedMotion();
  const demo = DEMOS[active];
  const demoImage =
    theme === "dark" ? "/landing/search-dark.webp" : "/landing/search-light.webp";

  useEffect(() => {
    if (paused || manual || reduced) return;
    const timer = window.setInterval(
      () => setActive((current) => (current + 1) % DEMOS.length),
      6500,
    );
    return () => window.clearInterval(timer);
  }, [manual, paused, reduced]);

  return (
    <section
      id="demo"
      className="relative scroll-mt-24 overflow-hidden border-y border-outline-variant/40 px-5 py-24 sm:px-8 sm:py-32"
    >
      <div
        className="pointer-events-none absolute inset-y-0 right-0 w-[64%] opacity-35 dark:opacity-30"
        aria-hidden="true"
      >
        <img
          src={demoImage}
          alt=""
          loading="lazy"
          className="h-full w-full object-cover"
        />
        <div className="absolute inset-0 bg-gradient-to-r from-surface via-surface/35 to-transparent" />
      </div>

      <div className="relative mx-auto grid max-w-7xl gap-12 lg:grid-cols-[0.72fr_1.28fr] lg:items-center">
        <Reveal>
          <p className="font-mono text-label-sm uppercase tracking-[0.22em] text-secondary">
            Démo
          </p>
          <h2 className="mt-3 text-[clamp(2.1rem,4.6vw,3.5rem)] font-semibold leading-[1.02] tracking-[-0.045em] text-on-surface">
            Une réponse.
            <span className="landing-gradient-text block">Sa source.</span>
          </h2>
          <p className="mt-4 text-body-md text-on-surface-variant">
            Cliquez. Vérifiez la preuve.
          </p>

          <div className="mt-8 space-y-2.5">
            {DEMOS.map((item, index) => (
              <button
                key={item.tab}
                type="button"
                onClick={() => {
                  setActive(index);
                  setManual(true);
                }}
                aria-pressed={active === index}
                className={cn(
                  "group flex w-full items-center gap-3 rounded-xl border px-4 py-3 text-left transition-all duration-300",
                  active === index
                    ? "border-secondary/40 bg-secondary/10"
                    : "border-outline-variant/40 bg-surface/40 hover:border-outline-variant hover:bg-surface-container-low/70",
                )}
              >
                <span
                  className={cn(
                    "h-1.5 w-1.5 rounded-full transition-colors",
                    active === index ? "bg-secondary" : "bg-outline",
                  )}
                />
                <span className="flex-1 text-body-sm font-medium text-on-surface">
                  {item.tab}
                </span>
                {active === index && (
                  <Check size={14} className="text-secondary" strokeWidth={2} />
                )}
              </button>
            ))}
          </div>

          <div className="mt-4 flex items-center gap-3">
            <div className="h-px flex-1 overflow-hidden bg-outline-variant/50">
              <span
                key={active}
                className={cn(
                  "demo-progress block h-px bg-gradient-to-r from-primary to-secondary",
                  (paused || manual || reduced) && "is-paused",
                )}
              />
            </div>
            <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-outline">
              {manual || paused || reduced ? "pause" : "auto"}
            </span>
          </div>
        </Reveal>

        <Reveal delay={120}>
          <div
            className="demo-card relative overflow-hidden rounded-3xl border border-outline-variant/50 bg-surface-container-low/85 p-5 shadow-[0_40px_120px_-60px_rgba(79,70,229,0.65)] backdrop-blur-xl sm:p-7"
            onMouseEnter={() => setPaused(true)}
            onMouseLeave={() => setPaused(false)}
            onFocusCapture={() => setPaused(true)}
            onBlurCapture={() => setPaused(false)}
          >
            <div className="pointer-events-none absolute -right-24 -top-24 h-56 w-56 rounded-full bg-primary-container/20 blur-3xl" />
            <div className="relative">
              <div className="flex items-center justify-between">
                <Logo
                  size={32}
                  className="gap-2"
                  wordmarkClassName="text-body-sm font-medium"
                />
                <span className="flex items-center gap-1.5 rounded-full border border-secondary/20 bg-secondary/10 px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider text-secondary">
                  <span className="h-1 w-1 rounded-full bg-secondary" />
                  RAG strict
                </span>
              </div>

              <div key={active} className="demo-panel mt-6">
                <div className="ml-auto w-fit max-w-[90%] rounded-2xl rounded-br-md bg-primary-container px-4 py-3 text-body-md text-on-primary-container">
                  {demo.question}
                </div>

                <div className="mt-5 flex items-start gap-3">
                  <LogoMark size={32} className="mt-0.5" />
                  <div className="min-w-0 flex-1">
                    <p className="text-[clamp(1.15rem,2vw,1.45rem)] font-medium leading-8 tracking-[-0.02em] text-on-surface">
                      {demo.answer}
                      <span className="ml-2 inline-flex translate-y-[-2px] items-center rounded bg-primary-container/15 px-1.5 py-0.5 font-mono text-label-sm text-primary">
                        [1]
                      </span>
                    </p>
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <span className="inline-flex max-w-full items-center gap-1.5 rounded-lg border border-outline-variant/50 bg-surface-container px-2 py-1 font-mono text-label-sm text-on-surface-variant">
                        <FileText size={12} strokeWidth={1.6} />
                        <span className="truncate">{demo.file}</span>
                      </span>
                      <span className="rounded-md bg-secondary/10 px-1.5 py-0.5 font-mono text-label-sm text-secondary">
                        p.{demo.page}
                      </span>
                      <span className="rounded-md border border-outline-variant/50 px-1.5 py-0.5 font-mono text-label-sm text-outline">
                        {demo.match}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              <div className="mt-7 flex items-center gap-2 rounded-xl border border-outline-variant/50 bg-surface-container-lowest/70 px-3 py-2.5">
                <Paperclip size={15} className="text-outline" strokeWidth={1.5} />
                <span className="flex-1 text-body-sm text-outline">Posez une question…</span>
                <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-primary-container text-white">
                  <Send size={13} strokeWidth={1.8} />
                </span>
              </div>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

function BentoCard({ item, theme }: { item: BentoItem; theme: Theme }) {
  const image = theme === "dark" ? item.imageDark : item.imageLight;
  return (
    <article className="bento-card group relative h-full min-h-[300px] overflow-hidden rounded-3xl border border-outline-variant/40">
      <img
        src={image}
        alt={item.alt}
        loading="lazy"
        className={cn("bento-image absolute inset-0 h-full w-full object-cover", item.position)}
      />
      <div className="bento-shade absolute inset-0" />
      <div className="bento-sweep pointer-events-none absolute inset-0" />

      <span className="absolute right-5 top-5 flex h-10 w-10 items-center justify-center rounded-xl border border-white/15 bg-white/10 text-white backdrop-blur-md transition-transform duration-500 group-hover:-translate-y-0.5 group-hover:rotate-3">
        <item.icon size={18} strokeWidth={1.6} />
      </span>

      <div className="relative flex h-full flex-col justify-end p-6">
        <p className="font-mono text-label-sm uppercase tracking-[0.22em] text-white/55">
          {item.eyebrow}
        </p>
        <h3 className="mt-2 max-w-md text-[clamp(1.35rem,2.5vw,2rem)] font-semibold leading-[1.08] tracking-[-0.03em] text-white">
          {item.title}
        </h3>
        <p className="mt-2 font-mono text-label-sm text-white/55">{item.meta}</p>
      </div>
    </article>
  );
}

export function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const { user } = useAuth();
  const [scrolled, setScrolled] = useState(false);
  const primaryTo = user ? "/chat" : "/register";
  const primaryLabel = user ? "Ouvrir mon espace" : "Essayer gratuitement";
  const heroImage =
    theme === "dark" ? "/landing/hero-dark.webp" : "/landing/hero-light.webp";

  useEffect(() => {
    const alternate = theme === "dark" ? LIGHT_ASSETS : DARK_ASSETS;
    for (const source of alternate) {
      const image = new Image();
      image.src = source;
    }
  }, [theme]);

  useEffect(() => {
    let frame = 0;
    const onScroll = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => setScrolled(window.scrollY > 12));
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", onScroll);
    };
  }, []);

  return (
    <div className="landing-page relative min-h-screen overflow-x-hidden bg-surface text-on-surface">
      <a
        href="#contenu"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-primary-container focus:px-4 focus:py-2 focus:text-body-sm focus:text-white"
      >
        Aller au contenu
      </a>

      <header
        className={cn(
          "fixed inset-x-0 top-0 z-50 border-b backdrop-blur-xl transition-all duration-500",
          scrolled
            ? "border-outline-variant/50 bg-surface/90 shadow-subtle"
            : "border-outline-variant/30 bg-surface/90 dark:border-transparent dark:bg-surface/35",
        )}
      >
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-5 sm:px-8">
          <Link to="/" aria-label="DocMind, retour à l'accueil">
            <Logo />
          </Link>

          <nav
            className="hidden items-center gap-7 text-body-sm text-on-surface-variant md:flex"
            aria-label="Navigation principale"
          >
            <a className="transition-colors hover:text-on-surface" href="#demo">
              Démo
            </a>
            <a className="transition-colors hover:text-on-surface" href="#produit">
              Produit
            </a>
            <a className="transition-colors hover:text-on-surface" href="#fonctionnement">
              Fonctionnement
            </a>
          </nav>

          <div className="flex items-center gap-2">
            <ThemeToggle theme={theme} onToggle={toggleTheme} />
            {!user && (
              <Link
                to="/login"
                className="hidden rounded-lg px-3 py-2 text-body-sm text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface sm:inline-flex"
              >
                Connexion
              </Link>
            )}
            <Link
              to={primaryTo}
              className="group inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary-container px-3.5 text-body-sm font-medium text-on-primary-container shadow-subtle transition-all duration-300 hover:-translate-y-0.5 hover:bg-primary-container/90"
            >
              <span className="hidden sm:inline">{primaryLabel}</span>
              <span className="sm:hidden">{user ? "Ouvrir" : "Essayer"}</span>
              <ArrowUpRight
                size={15}
                strokeWidth={1.9}
                className="transition-transform duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
              />
            </Link>
          </div>
        </div>
      </header>

      <main id="contenu">
        <Hero primaryTo={primaryTo} primaryLabel={primaryLabel} theme={theme} />

        <section
          aria-label="Formats et technologies"
          className="overflow-hidden border-b border-outline-variant/40 bg-surface-container-low/40 py-5"
        >
          <div className="landing-marquee">
            <div className="marquee-track flex w-max items-center gap-3 pr-3">
              {[...FORMATS, ...FORMATS].map((format, index) => (
                <span
                  key={`${format}-${index}`}
                  className="inline-flex items-center gap-2 rounded-full border border-outline-variant/40 bg-surface/60 px-3.5 py-1.5 font-mono text-label-sm text-on-surface-variant"
                >
                  <span className="h-1 w-1 rounded-full bg-secondary" />
                  {format}
                </span>
              ))}
            </div>
          </div>
        </section>

        <DemoSection theme={theme} />

        <section id="produit" className="scroll-mt-24 px-5 py-24 sm:px-8 sm:py-32">
          <div className="mx-auto max-w-7xl">
            <Reveal>
              <p className="font-mono text-label-sm uppercase tracking-[0.22em] text-secondary">
                Produit
              </p>
              <h2 className="mt-3 max-w-2xl text-[clamp(2.1rem,4.6vw,3.5rem)] font-semibold leading-[1.02] tracking-[-0.045em] text-on-surface">
                Moins de recherche.
                <span className="block text-on-surface-variant">Plus de réponses.</span>
              </h2>
            </Reveal>

            <div className="mt-12 grid gap-4 lg:grid-cols-3 lg:grid-rows-[320px_320px]">
              <Reveal className="lg:col-span-2">
                <BentoCard item={BENTO[0]} theme={theme} />
              </Reveal>
              <Reveal className="lg:row-span-2" delay={80}>
                <BentoCard item={BENTO[1]} theme={theme} />
              </Reveal>
              <Reveal className="lg:col-span-2" delay={120}>
                <BentoCard item={BENTO[2]} theme={theme} />
              </Reveal>
            </div>
          </div>
        </section>

        <section
          id="fonctionnement"
          className="scroll-mt-24 border-y border-outline-variant/40 bg-surface-container-low/30 px-5 py-20 sm:px-8"
        >
          <div className="mx-auto max-w-7xl">
            <Reveal className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
              <h2 className="text-[clamp(1.9rem,4vw,2.9rem)] font-semibold leading-[1.05] tracking-[-0.04em] text-on-surface">
                Trois gestes.
              </h2>
              <p className="font-mono text-[10px] uppercase tracking-[0.28em] text-outline">
                importer → indexer → demander
              </p>
            </Reveal>

            <div className="mt-10 grid gap-3 lg:grid-cols-3">
              {STEPS.map((step, index) => (
                <Reveal key={step.title} delay={index * 90}>
                  <article className="step-card group relative h-full overflow-hidden rounded-2xl border border-outline-variant/40 bg-surface/50 p-6 transition-colors duration-300 hover:border-outline-variant">
                    <div className="flex items-start justify-between">
                      <span className="flex h-11 w-11 items-center justify-center rounded-xl border border-outline-variant/50 bg-surface-container-lowest text-primary transition-transform duration-500 group-hover:-translate-y-0.5">
                        <step.icon size={19} strokeWidth={1.6} />
                      </span>
                      <span className="font-mono text-3xl font-semibold text-outline/25">
                        0{index + 1}
                      </span>
                    </div>
                    <h3 className="mt-10 text-headline-lg text-on-surface">{step.title}</h3>
                    <p className="mt-1.5 font-mono text-label-sm text-secondary">{step.meta}</p>
                    <span className="step-line absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-primary via-secondary to-transparent" />
                  </article>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        <section className="px-5 py-16 sm:px-8">
          <Reveal className="mx-auto max-w-7xl">
            <div className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-outline-variant/40 bg-outline-variant/30 lg:grid-cols-4">
              {STATS.map((stat) => (
                <Stat key={stat.label} {...stat} />
              ))}
            </div>
          </Reveal>
        </section>

        <section className="px-5 pb-24 sm:px-8 sm:pb-32">
          <Reveal>
            <div className="cta-panel relative overflow-hidden rounded-[2rem] border border-outline-variant/30">
              <img
                src={heroImage}
                alt=""
                loading="lazy"
                className="cta-image absolute inset-0 h-full w-full object-cover object-[62%_center]"
              />
              <div
                className={cn(
                  "absolute inset-0",
                  theme === "dark" ? "bg-[#070b16]/80" : "bg-white/55",
                )}
              />
              <div
                className={cn(
                  "absolute inset-0",
                  theme === "dark"
                    ? "bg-[radial-gradient(ellipse_at_center,rgba(7,11,22,0.55)_0%,transparent_62%)]"
                    : "bg-[radial-gradient(ellipse_at_center,rgba(255,255,255,0.55)_0%,transparent_68%)]",
                )}
              />
              <div
                className={cn(
                  "absolute inset-0 bg-gradient-to-t via-transparent to-transparent",
                  theme === "dark" ? "from-[#070b16]" : "from-surface/70",
                )}
              />

              <div className="relative flex min-h-[440px] flex-col items-center justify-center px-6 py-20 text-center">
                <p
                  className={cn(
                    "font-mono text-label-sm uppercase tracking-[0.32em]",
                    theme === "dark" ? "text-[#4fdbc8]" : "text-secondary",
                  )}
                >
                  DocMind
                </p>
                <h2
                  className={cn(
                    "mt-4 max-w-2xl text-[clamp(2rem,4.6vw,3.5rem)] font-semibold leading-[1.04] tracking-[-0.045em]",
                    theme === "dark" ? "text-white" : "text-on-surface",
                  )}
                >
                  La réponse est déjà dans vos documents.
                </h2>
                <Link
                  to={primaryTo}
                  className={cn(
                    "group mt-8 inline-flex h-12 items-center gap-2 rounded-xl px-6 text-body-sm font-medium transition-all duration-300 hover:-translate-y-0.5",
                    theme === "dark"
                      ? "bg-white text-[#0e1323] hover:bg-white/90"
                      : "bg-primary-container text-on-primary-container hover:bg-primary-container/90",
                  )}
                >
                  {primaryLabel}
                  <ArrowRight
                    size={16}
                    strokeWidth={1.9}
                    className="transition-transform duration-300 group-hover:translate-x-1"
                  />
                </Link>
              </div>
            </div>
          </Reveal>
        </section>
      </main>

      <footer className="border-t border-outline-variant/40 px-5 py-8 sm:px-8">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
          <Logo />
          <div className="flex items-center gap-5 text-body-sm text-on-surface-variant">
            <a className="transition-colors hover:text-on-surface" href="#demo">
              Démo
            </a>
            <a className="transition-colors hover:text-on-surface" href="#produit">
              Produit
            </a>
            {!user && (
              <Link className="transition-colors hover:text-on-surface" to="/login">
                Connexion
              </Link>
            )}
            <Link
              className="transition-colors hover:text-on-surface"
              to={user ? "/chat" : "/register"}
            >
              {user ? "Ouvrir l'app" : "Créer un compte"}
            </Link>
          </div>
          <p className="font-mono text-label-sm text-outline">
            © {new Date().getFullYear()} DocMind
          </p>
        </div>
      </footer>
    </div>
  );
}

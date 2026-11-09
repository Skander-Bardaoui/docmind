import { useId } from "react";

import { cn } from "@/lib/cn";

interface LogoProps {
  size?: number;
  showWordmark?: boolean;
  className?: string;
  wordmarkClassName?: string;
}

export function LogoMark({ size = 36, className }: { size?: number; className?: string }) {
  const gradientId = useId().replace(/[^a-zA-Z0-9_-]/g, "");

  return (
    <svg
      viewBox="0 0 48 48"
      width={size}
      height={size}
      className={cn("shrink-0", className)}
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient
          id={`${gradientId}-badge`}
          x1="5"
          y1="3"
          x2="43"
          y2="45"
          gradientUnits="userSpaceOnUse"
        >
          <stop stopColor="#6366F1" />
          <stop offset="0.52" stopColor="#4F46E5" />
          <stop offset="1" stopColor="#0D9488" />
        </linearGradient>
        <linearGradient
          id={`${gradientId}-page`}
          x1="16"
          y1="11"
          x2="33"
          y2="38"
          gradientUnits="userSpaceOnUse"
        >
          <stop stopColor="#FFFFFF" />
          <stop offset="1" stopColor="#E0E7FF" />
        </linearGradient>
      </defs>

      <rect width="48" height="48" rx="13" fill={`url(#${gradientId}-badge)`} />
      <rect
        x="0.75"
        y="0.75"
        width="46.5"
        height="46.5"
        rx="12.25"
        fill="none"
        stroke="#FFFFFF"
        strokeOpacity="0.18"
        strokeWidth="1.5"
      />

      <path
        d="M18.6 10.8h7.8l6 6v18a2.8 2.8 0 0 1-2.8 2.8H18.6a2.8 2.8 0 0 1-2.8-2.8V13.6a2.8 2.8 0 0 1 2.8-2.8Z"
        fill={`url(#${gradientId}-page)`}
      />
      <path d="M26.4 10.8v2.6a3.4 3.4 0 0 0 3.4 3.4h2.6Z" fill="#C7D2FE" />

      <g
        stroke="#4338CA"
        strokeOpacity="0.55"
        strokeWidth="1.5"
        strokeLinecap="round"
      >
        <path d="m20.6 23.7 7.2-1.1" />
        <path d="m27.8 22.6-3.4 8.6" />
        <path d="m24.4 31.2-3.8-7.5" />
      </g>
      <circle cx="20.6" cy="23.7" r="2.15" fill="#4338CA" />
      <circle cx="27.8" cy="22.6" r="2.15" fill="#0F766E" />
      <circle cx="24.4" cy="31.2" r="2.15" fill="#4338CA" />
    </svg>
  );
}

export function Logo({
  size = 36,
  showWordmark = true,
  className,
  wordmarkClassName,
}: LogoProps) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <LogoMark size={size} />
      {showWordmark && (
        <span
          className={cn(
            "text-headline-sm font-semibold tracking-tight text-on-surface",
            wordmarkClassName,
          )}
        >
          Doc
          <span className="bg-gradient-to-r from-primary-container to-secondary bg-clip-text text-transparent">
            Mind
          </span>
        </span>
      )}
    </span>
  );
}

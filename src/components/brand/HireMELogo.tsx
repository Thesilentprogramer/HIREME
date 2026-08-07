type Props = {
  showText?: boolean;
  size?: "sm" | "md" | "lg";
  className?: string;
};

const SIZES = {
  sm: { icon: 28, text: "text-sm" },
  md: { icon: 32, text: "text-base" },
  lg: { icon: 40, text: "text-lg" },
};

export function HireMELogo({ showText = true, size = "md", className = "" }: Props) {
  const dim = SIZES[size];
  return (
    <span className={`inline-flex items-center gap-2.5 ${className}`}>
      <svg
        width={dim.icon}
        height={dim.icon}
        viewBox="0 0 40 40"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden
        className="shrink-0"
      >
        <rect width="40" height="40" rx="10" fill="url(#hireme-grad)" />
        <path
          d="M12 10h5.5v8.2L22.5 10H28v20h-5.5V21.4L17.5 30H12V10z"
          fill="white"
        />
        <defs>
          <linearGradient id="hireme-grad" x1="8" y1="6" x2="34" y2="36" gradientUnits="userSpaceOnUse">
            <stop stopColor="#0075de" />
            <stop offset="1" stopColor="#005bab" />
          </linearGradient>
        </defs>
      </svg>
      {showText && (
        <span className={`font-semibold tracking-tight text-[var(--ink)] ${dim.text}`}>
          Hire<span className="text-[var(--primary)]">ME</span>
        </span>
      )}
    </span>
  );
}

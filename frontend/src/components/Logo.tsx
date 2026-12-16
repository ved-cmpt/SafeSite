import clsx from "clsx";

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={clsx("shrink-0", className ?? "size-7")} aria-hidden>
      <path d="M16 3.2c.8 0 1.5.4 1.9 1.1l11.3 19.6c.9 1.5-.2 3.4-1.9 3.4H4.7c-1.7 0-2.8-1.9-1.9-3.4L14.1 4.3c.4-.7 1.1-1.1 1.9-1.1z" fill="#F2B705" />
      <path d="M10.6 17.8l3.7 3.7 7.1-7.7" fill="none" stroke="#0F1B2D" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Logo({ dark, className }: { dark?: boolean; className?: string }) {
  return (
    <span className={clsx("inline-flex items-center gap-2", className)}>
      <LogoMark />
      <span className={clsx("text-[17px] font-bold tracking-tight", dark ? "text-white" : "text-navy-900")}>SafeSite</span>
    </span>
  );
}

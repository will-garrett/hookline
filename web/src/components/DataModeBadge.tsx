import type { DataMode } from "@/lib/api";

export function DataModeBadge({
  mode,
  label,
}: {
  mode: DataMode | string;
  label?: string;
}) {
  const live = mode === "live";
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-sm px-2.5 py-1 font-mono text-[11px] tracking-[0.08em] uppercase ${
        live ? "bg-[#0b6e4f] text-white" : "bg-[#14213d] text-[#f4f0e8]"
      }`}
    >
      <span className={`h-1.5 w-1.5 rounded-full bg-current ${live ? "animate-pulse-soft" : ""}`} />
      {label || (live ? "LIVE" : "FIXTURE / OFFLINE")}
    </span>
  );
}

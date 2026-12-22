const BEATS = [
  { at: 0, label: "0s" },
  { at: 10, label: "10s" },
  { at: 20, label: "20s" },
  { at: 30, label: "30s" },
];

export function HookTimeline({ structure }: { structure: string[] }) {
  const has = (key: string) => structure.some((s) => s.includes(key));
  const segments = [
    { key: "pattern-interrupt", label: "Interrupt", active: has("pattern-interrupt") || has("beat@0") },
    { key: "curiosity-gap", label: "Curiosity", active: has("curiosity-gap") || has("beat@10") },
    { key: "promise", label: "Promise", active: has("promise") || has("personal") || has("beat@20") },
  ];

  return (
    <div className="space-y-2">
      <div className="flex justify-between font-mono text-[10px] uppercase tracking-wider text-[var(--ink-soft)]">
        {BEATS.map((b) => (
          <span key={b.at}>{b.label}</span>
        ))}
      </div>
      <div className="relative flex h-3 overflow-hidden rounded-sm bg-[#d9e2ec]">
        {segments.map((seg, i) => (
          <div
            key={seg.key}
            className={`animate-bar h-full flex-1 border-r border-white/40 ${
              seg.active ? "bg-[var(--accent)]" : "bg-[#9aa8b8]/40"
            }`}
            style={{ animationDelay: `${i * 0.12}s` }}
            title={seg.label}
          />
        ))}
      </div>
      <div className="flex flex-wrap gap-2 text-xs text-[var(--ink-soft)]">
        {structure.length ? (
          structure.map((s) => (
            <span key={s} className="rounded-sm bg-white/70 px-2 py-0.5">
              {s}
            </span>
          ))
        ) : (
          <span>No hook structure detected</span>
        )}
      </div>
    </div>
  );
}

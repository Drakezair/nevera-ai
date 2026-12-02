type Node = { title: string; sub: string; items: string[]; tone: "ink" | "primary" | "basil" | "saffron"; host: string };

const BASE: Pick<Node, "title" | "tone">[] = [
  { title: "Next.js", tone: "ink" },
  { title: "FastAPI", tone: "primary" },
  { title: "Ollama", tone: "basil" },
];

export interface DiagramCopy {
  title: string;
  titleMobile: string;
  desc: string;
  caption: string;
  nodes: { host: string; sub: string; items: string[] }[];
}

const EDGES: [string, string][] = [["HTTPS", "CORS"], ["Tailscale", "WireGuard"]];

const TONE: Record<Node["tone"], { fill: string; stroke: string; text: string }> = {
  ink: { fill: "var(--surface)", stroke: "var(--line-strong)", text: "var(--ink)" },
  primary: { fill: "var(--primary-soft)", stroke: "var(--primary)", text: "var(--primary-soft-ink)" },
  basil: { fill: "var(--basil-soft)", stroke: "var(--basil)", text: "var(--basil-ink)" },
  saffron: { fill: "var(--saffron-soft)", stroke: "var(--saffron)", text: "var(--saffron-ink)" },
};

function Box({ n, x, y, w, h }: { n: Node; x: number; y: number; w: number; h: number }) {
  const t = TONE[n.tone];
  return (
    <g>
      <text x={x + 4} y={y - 12} fontSize="12" fontFamily="var(--font-mono)" letterSpacing="1.5" fill="var(--muted)">
        {n.host.toUpperCase()}
      </text>
      <rect x={x} y={y} width={w} height={h} rx="20" fill={t.fill} stroke={t.stroke} strokeWidth="1.5" />
      <text x={x + 22} y={y + 42} fontSize="26" fontWeight="600" fontFamily="var(--font-display)" fill="var(--ink)">
        {n.title}
      </text>
      <text x={x + 22} y={y + 64} fontSize="13" fill={t.text} fontWeight="600">
        {n.sub}
      </text>
      {n.items.map((it, i) => (
        <g key={it}>
          <circle cx={x + 26} cy={y + 94 + i * 24} r="3" fill={t.stroke} />
          <text x={x + 38} y={y + 98 + i * 24} fontSize="13.5" fill="var(--ink-soft)">
            {it}
          </text>
        </g>
      ))}
    </g>
  );
}

function Arrow({ x1, y1, x2, y2, label, vertical }: { x1: number; y1: number; x2: number; y2: number; label: [string, string]; vertical?: boolean }) {
  const mx = (x1 + x2) / 2;
  const my = (y1 + y2) / 2;
  return (
    <g>
      <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="var(--line-strong)" strokeWidth="2" strokeDasharray="6 6" markerEnd="url(#arrow)">
        <animate attributeName="stroke-dashoffset" from="24" to="0" dur="1.2s" repeatCount="indefinite" />
      </line>
      <text
        x={vertical ? mx + 16 : mx}
        y={vertical ? my - 8 : my - 14}
        textAnchor={vertical ? "start" : "middle"}
        fontSize="12"
        fontWeight="600"
        fontFamily="var(--font-mono)"
        fill="var(--ink-soft)"
      >
        {label[0]}
      </text>
      <text
        x={vertical ? mx + 16 : mx}
        y={vertical ? my + 10 : my + 24}
        textAnchor={vertical ? "start" : "middle"}
        fontSize="11"
        fontFamily="var(--font-mono)"
        fill="var(--muted)"
      >
        {label[1]}
      </text>
    </g>
  );
}

const Defs = () => (
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M0 0L10 5L0 10z" fill="var(--line-strong)" />
    </marker>
  </defs>
);

export function ArchitectureDiagram({ t }: { t: DiagramCopy }) {
  const NODES: Node[] = BASE.map((b, i) => ({ ...b, ...t.nodes[i] }));
  const w = 250;
  const h = 150;
  const xs = [20, 375, 730];
  const y = 50;
  return (
    <figure className="rounded-[var(--radius-xl)] border border-line bg-bg-subtle p-4 sm:p-6">
      <svg viewBox="0 0 1000 250" className="hidden w-full md:block" role="img" aria-labelledby="arch-title arch-desc">
        <title id="arch-title">{t.title}</title>
        <desc id="arch-desc">{t.desc}</desc>
        <Defs />
        {NODES.map((n, i) => (
          <Box key={n.title} n={n} x={xs[i]} y={y} w={w} h={h} />
        ))}
        {EDGES.map((label, i) => (
          <Arrow key={label[0]} x1={xs[i] + w + 8} y1={y + h / 2} x2={xs[i + 1] - 10} y2={y + h / 2} label={label} />
        ))}
      </svg>
      <svg viewBox="0 0 320 640" className="mx-auto w-full max-w-sm md:hidden" role="img" aria-labelledby="arch-title-m">
        <title id="arch-title-m">{t.titleMobile}</title>
        <Defs />
        {NODES.map((n, i) => (
          <Box key={n.title} n={n} x={20} y={30 + i * 215} w={280} h={h} />
        ))}
        {EDGES.map((label, i) => (
          <Arrow key={label[0]} vertical x1={70} y1={30 + i * 215 + h + 6} x2={70} y2={30 + (i + 1) * 215 - 28} label={label} />
        ))}
      </svg>
      <figcaption className="mt-3 text-center text-sm text-muted">
        {t.caption}
      </figcaption>
    </figure>
  );
}

// Live-by-design section. Copy on the left, a static snapshot of the real
// dashboard on the right: a tool-call feed, phase, finding count, cost meter.
// A styled still of the actual UI, not an invented terminal transcript. The
// "Watch a demo run" button opens /demo, where the same cockpit replays a
// scripted OWASP Juice Shop engagement with no backend and no spend.

import Link from "next/link";

import Section from "@/components/Section";

const FEED: { tool: string; note: string; hit?: boolean }[] = [
  { tool: "run_shell", note: "nmap -sV -p 3000  Node.js Express" },
  { tool: "http_request", note: "/rest/products/search  SQLi UNION", hit: true },
  { tool: "http_request", note: "POST /rest/user/login  ' OR 1=1--  admin", hit: true },
  { tool: "http_request", note: "/ftp/..%2500.md  file read", hit: true },
  { tool: "report.write", note: "4 findings  2 critical" },
];

export default function LiveDashboard() {
  return (
    <Section id="live" eyebrow="live by design">
      <div className="grid gap-14 lg:grid-cols-2 lg:items-center">
        <div>
          <h2 className="text-3xl font-semibold tracking-tight text-text sm:text-5xl">
            Watch every move as it happens.
          </h2>
          <p className="mt-5 max-w-md text-base leading-relaxed text-muted">
            The attack engine streams a live feed of what it&apos;s doing: the
            phase it&apos;s in, every tool call it makes, each finding the moment
            it lands, and exactly what the run is costing you. You&apos;re never
            staring at a spinner waiting for a PDF. You watch it work.
          </p>

          <Link
            href="/demo"
            className="mt-9 inline-flex h-11 items-center gap-2 rounded-md bg-accent px-6 text-sm font-semibold text-white transition-colors hover:bg-accent-bright active:scale-[0.98]"
          >
            Watch a demo run
            <svg
              width="15"
              height="15"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              aria-hidden
            >
              <path d="M5 12h14M13 6l6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </Link>
          <p className="mt-3 text-xs text-faint">
            Scripted run against OWASP Juice Shop. No sign-in, nothing live.
          </p>
        </div>

        {/* dashboard snapshot: a still of the real (dark) product UI, so it
            stays dark-themed even when this section is light. */}
        <div
          data-theme="dark"
          className="overflow-hidden rounded-xl border border-white/10 bg-surface"
          style={{ boxShadow: "0 20px 60px rgba(0,0,0,0.5)" }}
        >
          <div className="flex items-center justify-between border-b border-white/10 px-5 py-3">
            <span className="font-mono text-xs text-faint">juice-shop</span>
            <span className="font-mono text-xs text-accent-bright">attacking</span>
          </div>

          {/* stat row */}
          <div className="grid grid-cols-3 divide-x divide-white/10 border-b border-white/10">
            {[
              ["findings", "4"],
              ["critical", "2"],
              ["spend", "$1.63"],
            ].map(([label, value]) => (
              <div key={label} className="px-5 py-4">
                <div className="text-xl font-semibold tracking-tight text-text">
                  {value}
                </div>
                <div className="mt-1 font-mono text-[11px] uppercase tracking-widest text-faint">
                  {label}
                </div>
              </div>
            ))}
          </div>

          {/* tool-call feed */}
          <ul className="px-5 py-4 font-mono text-[13px] leading-relaxed">
            {FEED.map((row, i) => (
              <li key={i} className="flex items-baseline gap-3 py-1">
                <span className={row.hit ? "text-accent-bright" : "text-muted"}>
                  {row.tool}
                </span>
                <span className="truncate text-faint">{row.note}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Section>
  );
}

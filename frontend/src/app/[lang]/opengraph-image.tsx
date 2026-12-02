import { ImageResponse } from "next/og";
import { getDictionary } from "@/i18n";

export const alt = "Nevera AI";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default async function OpengraphImage({ params }: { params: Promise<{ lang: string }> }) {
  const t = (await getDictionary((await params).lang)).meta;
  const CHIPS = t.ogChips;
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", background: "#fbf7f0", padding: 72, fontFamily: "Georgia, serif" }}>
        <div style={{ display: "flex", flexDirection: "column", flex: 1, justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
            <svg width="64" height="64" viewBox="0 0 32 32">
              <rect x="6" y="3" width="20" height="26" rx="5" fill="#c8441f" />
              <path d="M6 13h20" stroke="#fffaf3" strokeWidth="1.6" />
              <rect x="9.5" y="6.5" width="1.8" height="4" rx=".9" fill="#fffaf3" />
              <rect x="9.5" y="16" width="1.8" height="6" rx=".9" fill="#fffaf3" />
              <path d="M20 22c0-3 1.4-5.2 4-6.2-.2 2.9-1.5 5.1-4 6.2Z" fill="#e5a92e" />
            </svg>
            <span style={{ fontSize: 44, color: "#1d2520", fontWeight: 700 }}>Nevera AI</span>
          </div>
          <div style={{ display: "flex", flexDirection: "column" }}>
            <span style={{ fontSize: 76, lineHeight: 1.04, color: "#1d2520", fontWeight: 700, maxWidth: 700 }}>
              {t.ogHeadline}
            </span>
            <span style={{ marginTop: 24, fontSize: 30, color: "#5f6a62", fontFamily: "sans-serif" }}>
              {t.ogSub}
            </span>
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", gap: 16, width: 300 }}>
          {CHIPS.map((c, i) => (
            <div
              key={c}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 12,
                alignSelf: i % 2 ? "flex-end" : "flex-start",
                background: "#fffdf9",
                border: i === 4 ? "3px dashed #e5a92e" : "2px solid #e6dccd",
                borderRadius: 999,
                padding: "14px 26px",
                fontSize: 30,
                fontFamily: "sans-serif",
                color: "#1d2520",
                boxShadow: "0 10px 24px rgba(60,40,20,0.12)",
              }}
            >
              <div style={{ width: 14, height: 14, borderRadius: 999, background: i === 4 ? "#e5a92e" : "#2c6a4c" }} />
              {c}
            </div>
          ))}
        </div>
      </div>
    ),
    size,
  );
}

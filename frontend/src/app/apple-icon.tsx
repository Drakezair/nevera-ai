import { ImageResponse } from "next/og";

export const size = { width: 180, height: 180 };
export const contentType = "image/png";

export default function AppleIcon() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", alignItems: "center", justifyContent: "center", background: "#fbf7f0" }}>
        <svg width="140" height="140" viewBox="0 0 32 32">
          <rect x="6" y="3" width="20" height="26" rx="5" fill="#c8441f" />
          <path d="M6 13h20" stroke="#fffaf3" strokeWidth="1.6" />
          <rect x="9.5" y="6.5" width="1.8" height="4" rx=".9" fill="#fffaf3" />
          <rect x="9.5" y="16" width="1.8" height="6" rx=".9" fill="#fffaf3" />
          <path d="M20 22c0-3 1.4-5.2 4-6.2-.2 2.9-1.5 5.1-4 6.2Z" fill="#e5a92e" />
        </svg>
      </div>
    ),
    size,
  );
}

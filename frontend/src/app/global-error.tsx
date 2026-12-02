"use client";

export default function GlobalError({ retry }: { error: unknown; retry: () => void }) {
  return (
    <html lang="es">
      <body
        style={{
          margin: 0,
          minHeight: "100vh",
          display: "grid",
          placeItems: "center",
          fontFamily: "system-ui, sans-serif",
          background: "#fbf7f0",
          color: "#1d2520",
        }}
      >
        <title>Error · Nevera AI</title>
        <div style={{ textAlign: "center", padding: 24, maxWidth: 420 }}>
          <h1 style={{ fontFamily: "Georgia, serif", fontSize: 36, margin: 0 }}>Algo salió muy mal · Something went wrong</h1>
          <p style={{ color: "#5f6a62" }}>La aplicación encontró un error grave. Intenta recargar.<br />The app hit a serious error. Try reloading.</p>
          <button
            onClick={() => retry()}
            style={{ marginTop: 16, background: "#c8441f", color: "#fffaf3", border: 0, borderRadius: 999, padding: "12px 22px", fontWeight: 600, cursor: "pointer" }}
          >
            Reintentar · Retry
          </button>
        </div>
      </body>
    </html>
  );
}

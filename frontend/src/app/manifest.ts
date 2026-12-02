import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Nevera AI",
    short_name: "Nevera AI",
    description: "Foto de tu nevera → ingredientes → 3 recetas. IA local, sin APIs de pago.",
    start_url: "/es/app",
    display: "standalone",
    background_color: "#fbf7f0",
    theme_color: "#c8441f",
    lang: "es",
    icons: [
      { src: "/icon.svg", sizes: "any", type: "image/svg+xml" },
      { src: "/apple-icon", sizes: "180x180", type: "image/png" },
    ],
  };
}

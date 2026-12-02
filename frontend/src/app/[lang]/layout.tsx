import type { Metadata, Viewport } from "next";
import { Fraunces, Instrument_Sans, JetBrains_Mono } from "next/font/google";
import { Toaster } from "sonner";
import { HealthProvider } from "@/components/health-provider";
import { Footer } from "@/components/site/footer";
import { Header } from "@/components/site/header";
import { THEME_SCRIPT } from "@/components/theme-toggle";
import { TooltipProvider } from "@/components/ui/tooltip";
import { getDictionary, resolveLocale } from "@/i18n";
import { I18nProvider } from "@/i18n/client";
import { LOCALES, LOCALE_TAGS } from "@/i18n/config";
import { SITE } from "@/lib/utils";
import "../globals.css";

const display = Fraunces({ subsets: ["latin"], variable: "--font-display", axes: ["SOFT", "opsz"], display: "swap" });
const body = Instrument_Sans({ subsets: ["latin"], variable: "--font-body", display: "swap" });
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono", display: "swap", weight: ["400", "600"] });

export function generateStaticParams() {
  return LOCALES.map((lang) => ({ lang }));
}

export async function generateMetadata({ params }: LayoutProps<"/[lang]">): Promise<Metadata> {
  const lang = resolveLocale((await params).lang);
  const t = await getDictionary(lang);
  return {
    metadataBase: new URL(SITE.url),
    title: { default: t.meta.title, template: t.meta.titleTemplate },
    description: t.meta.description,
    applicationName: SITE.name,
    keywords: ["recetas", "recipes", "computer vision", "LLM local", "Ollama", "IA", "AI", "FastAPI", "Next.js"],
    alternates: {
      canonical: `/${lang}`,
      languages: { ...Object.fromEntries(LOCALES.map((l) => [LOCALE_TAGS[l], `/${l}`])), "x-default": "/es" },
    },
    openGraph: {
      type: "website",
      locale: LOCALE_TAGS[lang].replace("-", "_"),
      alternateLocale: LOCALES.filter((l) => l !== lang).map((l) => LOCALE_TAGS[l].replace("-", "_")),
      siteName: SITE.name,
      title: t.meta.title,
      description: t.meta.description,
    },
    twitter: { card: "summary_large_image", title: SITE.name, description: t.meta.description },
  };
}

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#fbf7f0" },
    { media: "(prefers-color-scheme: dark)", color: "#151714" },
  ],
  width: "device-width",
  initialScale: 1,
};

export default async function RootLayout({ children, params }: LayoutProps<"/[lang]">) {
  const lang = resolveLocale((await params).lang);
  const dict = await getDictionary(lang);
  return (
    <html
      lang={lang}
      data-theme="light"
      suppressHydrationWarning
      className={`${display.variable} ${body.variable} ${mono.variable} h-full antialiased`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="flex min-h-full flex-col">
        <I18nProvider lang={lang} dict={dict}>
          <HealthProvider>
            <TooltipProvider>
              <Header />
              <main id="main-content" className="flex-1">
                {children}
              </main>
              <Footer />
              <Toaster
                position="top-center"
                closeButton
                toastOptions={{
                  classNames: {
                    toast: "!rounded-2xl !border-line !bg-surface !text-ink !shadow-lg !font-sans",
                    description: "!text-muted",
                    actionButton: "!bg-primary !text-primary-ink !rounded-full !font-semibold",
                    cancelButton: "!rounded-full",
                  },
                }}
              />
            </TooltipProvider>
          </HealthProvider>
        </I18nProvider>
      </body>
    </html>
  );
}

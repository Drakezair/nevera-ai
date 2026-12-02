import type { Metadata } from "next";
import { NeveraApp } from "@/components/app/nevera-app";
import { getDictionary } from "@/i18n";

export async function generateMetadata({ params }: PageProps<"/[lang]/app">): Promise<Metadata> {
  const t = (await getDictionary((await params).lang)).app;
  return { title: t.metaTitle, description: t.metaDescription };
}

export default function AppPage() {
  return <NeveraApp />;
}

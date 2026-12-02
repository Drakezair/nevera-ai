import type { MetadataRoute } from "next";
import { LOCALES, LOCALE_TAGS } from "@/i18n/config";
import { SITE } from "@/lib/utils";

const PATHS = ["", "/app", "/bajo-el-capo", "/evals", "/fine-tuning"];

export default function sitemap(): MetadataRoute.Sitemap {
  return PATHS.flatMap((p) =>
    LOCALES.map((lang) => ({
      url: `${SITE.url}/${lang}${p}`,
      alternates: { languages: Object.fromEntries(LOCALES.map((l) => [LOCALE_TAGS[l], `${SITE.url}/${l}${p}`])) },
    })),
  );
}

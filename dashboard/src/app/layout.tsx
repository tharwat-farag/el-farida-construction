import type { Metadata } from "next";
import { I18nProvider } from "@/lib/i18n";
import PortalShell from "@/components/portal/PortalShell";
import "./globals.css";

export const metadata: Metadata = {
  title: "EL FARIDA CONSTRUCTION — Construction Intelligence",
  description:
    "Integrated bilingual business intelligence portal for construction and real estate operations, powered by the SiteLedger Gold dimensional warehouse.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" dir="ltr">
      <body>
        <I18nProvider>
          <PortalShell>{children}</PortalShell>
        </I18nProvider>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SiteLedger Analytics — EL FARIDA CONSTRUCTION",
  description:
    "Read-only executive analytics dashboard powered by the Gold dimensional star schema.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

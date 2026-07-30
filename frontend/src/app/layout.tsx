import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "GameScope — Oyun Keşfi", template: "%s · GameScope" },
  description: "Steam ve RAWG verileriyle oyunları keşfet, karşılaştır ve incele.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="tr">
      <body>{children}</body>
    </html>
  );
}

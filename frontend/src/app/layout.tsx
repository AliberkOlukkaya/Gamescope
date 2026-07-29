import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GameScope Intelligence Platform",
  description: "Game data, trends, prices and intelligence in one platform.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

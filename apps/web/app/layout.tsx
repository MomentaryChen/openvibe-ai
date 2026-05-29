import "./globals.css";
import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "OpenVibe AI",
  description: "Context-aware vibe recommendations for your city moments."
};

type RootLayoutProps = {
  children: ReactNode;
};

export default function RootLayout({ children }: RootLayoutProps): JSX.Element {
  return (
    <html lang="zh-Hant">
      <body>{children}</body>
    </html>
  );
}

import "./globals.css";
import type { Metadata } from "next";
import type { ReactNode } from "react";

import { ToastProvider } from "@/components/ui/toast-provider";

export const metadata: Metadata = {
  title: "OpenVibe 營運後台",
  description: "openvibe-ai 內部營運控制台",
};

type RootLayoutProps = {
  children: ReactNode;
};

export default function RootLayout({ children }: RootLayoutProps): JSX.Element {
  return (
    <html lang="zh-Hant">
      <body>
        <ToastProvider>{children}</ToastProvider>
      </body>
    </html>
  );
}

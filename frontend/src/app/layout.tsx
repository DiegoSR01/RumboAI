import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { Header } from "@/components/layout/Header";
import { AppProviders } from "@/components/providers/AppProviders";
import { ServiceWorkerRegister } from "@/components/pwa/ServiceWorkerRegister";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "RumboAI · Descubre lugares que van contigo", template: "%s · RumboAI" },
  description:
    "Recomendaciones de restaurantes, cafeterías y museos que combinan cercanía, intención y tus gustos, con explicaciones generadas por IA.",
  manifest: "/manifest.webmanifest",
  icons: { icon: "/icon.svg", apple: "/icon.svg" },
  appleWebApp: { capable: true, title: "RumboAI", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  themeColor: "#f6f3ee",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="es">
      <body className="flex min-h-full flex-col">
        <AppProviders>
          <Header />
          <main className="flex-1">{children}</main>
        </AppProviders>
        <ServiceWorkerRegister />
      </body>
    </html>
  );
}

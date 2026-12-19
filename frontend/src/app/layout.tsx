import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { Header } from "@/components/layout/Header";
import { AppProviders } from "@/components/providers/AppProviders";
import { ServiceWorkerRegister } from "@/components/pwa/ServiceWorkerRegister";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Rumbo · Qué hacer en cualquier ciudad del mundo", template: "%s · Rumbo" },
  description:
    "Encuentra restaurantes, cafés, museos, parques y vida nocturna en cualquier ciudad del mundo. Dinos qué se te antoja y te explicamos por qué cada lugar encaja contigo.",
  manifest: "/manifest.webmanifest",
  icons: { icon: "/icon.svg", apple: "/icon.svg" },
  appleWebApp: { capable: true, title: "RumboAI", statusBarStyle: "default" },
};

export const viewport: Viewport = {
  themeColor: "#f5f7fa",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="es">
      <body className="flex min-h-full flex-col bg-paper text-ink">
        <AppProviders>
          <Header />
          <main className="flex-1">{children}</main>
        </AppProviders>
        <ServiceWorkerRegister />
      </body>
    </html>
  );
}

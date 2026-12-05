import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { Analytics } from "@vercel/analytics/react";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "GuestPostIQ — Guest-Post & Content SEO Acceptance Predictor",
  description:
    "Pre-editorial AI screening for guest-post pitches and blog drafts: acceptance probability, organic engagement tier, SEO diagnostics, and drift monitoring.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={`${inter.className} min-h-screen antialiased`}>
        {children}
        <Analytics />
      </body>
    </html>
  );
}

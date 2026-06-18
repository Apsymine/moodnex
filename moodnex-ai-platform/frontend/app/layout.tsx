import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Moodnex AI Marketing Platform",
  description: "Multi-sites AI marketing platform MVP"
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}

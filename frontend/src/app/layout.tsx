import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ChainShield AI | Blockchain Risk Intelligence",
  description: "Local-first EVM wallet screening and exposure investigation workspace.",
  applicationName: "ChainShield AI",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}

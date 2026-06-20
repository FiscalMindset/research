import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Aurora Research Engine",
  description: "Full-control, fully-observable agentic research engine",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-aurora-bg text-aurora-text antialiased">
        {children}
      </body>
    </html>
  );
}

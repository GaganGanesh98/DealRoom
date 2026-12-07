import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = { title: "Deal Room" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-slate-50 text-slate-900 antialiased">
        <main className="mx-auto max-w-5xl p-8">{children}</main>
      </body>
    </html>
  );
}

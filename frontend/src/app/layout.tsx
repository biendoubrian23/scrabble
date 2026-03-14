import type { Metadata } from "next";
import "./globals.css";
import Sidebar from "@/components/Sidebar";

export const metadata: Metadata = {
  title: "Scrabble AI Arena",
  description: "Faites jouer les IA au Scrabble entre elles",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="fr">
      <body className="flex min-h-screen bg-scrabble-bg">
        <Sidebar />
        <main className="flex-1 ml-64 p-6 overflow-auto">
          {children}
        </main>
      </body>
    </html>
  );
}

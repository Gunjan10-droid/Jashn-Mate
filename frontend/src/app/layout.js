import { Fraunces, Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import "./festive-snow.css";
import "./fancy.css";
import FestiveRoot from "@/components/theme/FestiveRoot";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const fraunces = Fraunces({
  variable: "--font-display",
  subsets: ["latin"],
  axes: ["opsz"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata = {
  title: "Jashn-Mate",
  description: "Plan every celebration: events, gifts, reminders and Secret Santa.",
};

export default function RootLayout({ children }) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} ${fraunces.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col"><FestiveRoot>{children}</FestiveRoot></body>
    </html>
  );
}

import type { Metadata } from "next";
import { Inter, Onest, PT_Serif } from "next/font/google";
import { Suspense } from "react";
import { Shell } from "@/components/Shell";
import "./globals.css";

const inter = Inter({ variable: "--font-inter", subsets: ["latin", "latin-ext"] });
// Headings and big numbers. Checked: has every Azerbaijani letter (Ə ə Ş ş Ğ ğ I ı İ), unlike Manrope (no Ə).
const display = Onest({ variable: "--font-display", subsets: ["latin", "latin-ext"], weight: ["500", "600", "700", "800"] });
const serif = PT_Serif({ variable: "--font-serif", subsets: ["latin", "latin-ext"], weight: ["400", "700"] });

export const metadata: Metadata = {
  title: "Sənəd Yönləndir",
  description: "Daxil olan sənədlərin AI ilə yönləndirilməsi",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="az" className={`${inter.variable} ${display.variable} ${serif.variable}`} suppressHydrationWarning>
      <head>
        {/* Apply the saved theme before first paint so dark mode doesn't flash white. */}
        <script dangerouslySetInnerHTML={{ __html: "try{if(localStorage.getItem('theme')==='dark')document.documentElement.dataset.theme='dark'}catch(e){}" }} />
      </head>
      <body>
        {/* Shell reads the URL (usePathname); on dynamic routes that value only exists at runtime. */}
        <Suspense fallback={<div className="app"><aside className="side" /></div>}>
          <Shell>{children}</Shell>
        </Suspense>
      </body>
    </html>
  );
}

import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Plan2CAD AI - Convert Floor Plans to CAD",
  description: "Upload floor plan images and convert them to CAD-ready DXF files using AI-powered extraction",
  keywords: ["CAD", "floor plan", "DXF", "architecture", "AI", "conversion"],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <div className="min-h-screen flex flex-col">
          {/* Header */}
          <header className="fixed top-0 left-0 right-0 z-50 glass-card rounded-none border-t-0 border-x-0">
            <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
              <a href="/" className="flex items-center gap-3 group">
                <div className="w-10 h-10 bg-gradient-to-br from-blue-500 to-cyan-500 rounded-xl flex items-center justify-center shadow-lg group-hover:scale-105 transition-all duration-300">
                  <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 17V7m0 10a2 2 0 01-2 2H5a2 2 0 01-2-2V7a2 2 0 012-2h2a2 2 0 012 2m0 10a2 2 0 002 2h2a2 2 0 002-2M9 7a2 2 0 012-2h2a2 2 0 012 2m0 10V7m0 10a2 2 0 002 2h2a2 2 0 002-2V7a2 2 0 00-2-2h-2a2 2 0 00-2 2" />
                  </svg>
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xl font-bold text-gradient-primary block tracking-tight">Plan2CAD AI</span>
                    <span className="px-1.5 py-0.5 rounded text-[10px] font-black bg-blue-50 text-blue-600 border border-blue-100 uppercase tracking-tighter">Beta</span>
                  </div>
                  <p className="text-[10px] text-slate-400 uppercase tracking-widest font-medium">Neural Engineering Engine</p>
                </div>
              </a>

              <nav className="flex items-center gap-4">
                <a href="/" className="btn btn-secondary text-sm">
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                  </svg>
                  New Upload
                </a>
                <a href="/jobs" className="btn btn-secondary text-sm">
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                  </svg>
                  My Jobs
                </a>
              </nav>
            </div>
          </header>

          {/* Main Content */}
          <main className="flex-1 pb-8" style={{ paddingTop: '8rem' }}>
            {children}
          </main>

          {/* Footer */}
          <footer className="border-t border-slate-100 py-6 text-center text-sm text-slate-400">
            <p>Plan2CAD AI — Powered by AI-driven feature extraction</p>
          </footer>
        </div>
      </body>
    </html>
  );
}

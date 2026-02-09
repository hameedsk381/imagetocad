"use client";

import { useState, useRef, useCallback } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    const files = e.dataTransfer.files;
    if (files.length > 0) {
      handleFile(files[0]);
    }
  }, []);

  const handleFileSelect = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files && files.length > 0) {
      handleFile(files[0]);
    }
  }, []);

  const handleFile = async (file: File) => {
    // Validate file type
    const allowedTypes = ["image/jpeg", "image/png", "application/pdf"];
    if (!allowedTypes.includes(file.type)) {
      setError("Please upload a JPG, PNG, or PDF file.");
      return;
    }

    // Validate file size (50MB max)
    const maxSize = 50 * 1024 * 1024;
    if (file.size > maxSize) {
      setError("File size must be less than 50MB.");
      return;
    }

    setError(null);
    setIsUploading(true);
    setUploadProgress(0);

    // Simulate upload progress
    const progressInterval = setInterval(() => {
      setUploadProgress((prev) => {
        if (prev >= 90) {
          clearInterval(progressInterval);
          return 90;
        }
        return prev + 10;
      });
    }, 200);

    try {
      const result = await api.uploadFile(file);
      clearInterval(progressInterval);
      setUploadProgress(100);

      // Navigate to job page
      setTimeout(() => {
        router.push(`/jobs/${result.job_id}`);
      }, 500);
    } catch (err) {
      clearInterval(progressInterval);
      setError(err instanceof Error ? err.message : "Upload failed");
      setIsUploading(false);
      setUploadProgress(0);
    }
  };

  return (
    <div className="max-w-5xl mx-auto px-6 pt-10 pb-20">
      {/* Hero Section */}
      <div className="text-center mb-20 animate-fade-in">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-xs font-bold tracking-widest uppercase mb-6">
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-blue-500"></span>
          </span>
          Next-Gen AI Vectorization
        </div>
        <h1 className="text-gradient">
          Transform Your Floor Plans <br />
          Into Precise <span className="text-gradient-primary">CAD Models</span>
        </h1>
        <p className="text-xl text-slate-600 max-w-2xl mx-auto leading-relaxed">
          The professional AI workflow for architects and designers. Extract walls,
          doors, windows, and annotations instantly from images and PDFs.
        </p>
      </div>

      {/* Upload Zone */}
      <div className="max-w-3xl mx-auto">
        <div
          className={`relative p-16 border-2 border-dashed rounded-[3rem] text-center transition-all duration-500 overflow-hidden cursor-pointer ${isDragging
            ? "border-blue-500 bg-blue-500/5 scale-[1.02]"
            : "border-slate-200 bg-white shadow-sm hover:border-blue-500/50 hover:bg-blue-50/30"
            } ${isUploading ? "pointer-events-none shadow-2xl shadow-blue-500/5" : ""}`}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          onClick={() => !isUploading && fileInputRef.current?.click()}
        >
          {/* Animated Scan Line */}
          {(isDragging || isUploading) && (
            <div className="absolute top-0 left-0 w-full h-1 bg-linear-to-r from-transparent via-blue-500 to-transparent animate-scan opacity-50" />
          )}

          <input
            ref={fileInputRef}
            type="file"
            accept=".jpg,.jpeg,.png,.pdf"
            onChange={handleFileSelect}
            className="hidden"
          />

          {isUploading ? (
            <div className="space-y-8 animate-fade-in">
              <div className="relative w-24 h-24 mx-auto">
                <div className="absolute inset-0 bg-blue-500/20 blur-2xl rounded-full animate-pulse" />
                <div className="relative w-full h-full bg-linear-to-br from-blue-600 to-blue-700 rounded-[2rem] flex items-center justify-center shadow-xl shadow-blue-500/10 border border-white/20">
                  <svg className="w-10 h-10 text-white animate-spin" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                  </svg>
                </div>
              </div>
              <div>
                <h3 className="text-2xl font-black text-slate-800 mb-2 tracking-tight">ANALYZING GEOMETRY</h3>
                <p className="text-slate-500 text-sm font-medium tracking-wide uppercase">Ingesting raster data for neural segmentation...</p>
              </div>
              <div className="max-w-sm mx-auto">
                <div className="h-1.5 w-full bg-slate-200 rounded-full overflow-hidden">
                  <div
                    className="h-full bg-linear-to-r from-blue-600 to-cyan-500 transition-all duration-300 relative overflow-hidden"
                    style={{ width: `${uploadProgress}%` }}
                  >
                    <div className="absolute inset-0 bg-white/20 animate-shimmer" />
                  </div>
                </div>
                <div className="flex justify-between items-center mt-4">
                  <p className="text-[10px] font-black font-mono text-blue-600 tracking-widest uppercase">Stream: Active</p>
                  <p className="text-xs font-black text-slate-800">{uploadProgress}%</p>
                </div>
              </div>
            </div>
          ) : (
            <div className="animate-fade-in group/zone">
              <div className="w-28 h-28 mx-auto mb-10 relative">
                <div className="absolute inset-0 bg-blue-500/5 blur-3xl rounded-full group-hover/zone:bg-blue-500/10 transition-all duration-700" />
                <div className="relative w-full h-full bg-slate-50 border border-slate-200 rounded-[2.5rem] flex items-center justify-center shadow-inner group-hover/zone:scale-110 group-hover/zone:border-blue-500/30 transition-all duration-500">
                  <svg className="w-12 h-12 text-blue-600 group-hover/zone:text-blue-500 transition-colors" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                  </svg>
                </div>
              </div>
              <h3 className="text-3xl font-black text-slate-800 mb-4 tracking-tighter uppercase">
                Initialize Pipeline
              </h3>
              <p className="text-slate-500 mb-10 max-w-sm mx-auto font-medium leading-relaxed">
                Drag raster blueprints here or <span className="text-blue-600 font-bold decoration-blue-500/30 hover:text-blue-500 transition-colors">browse localized storage</span>
              </p>
              <div className="flex items-center justify-center gap-4">
                {[
                  { label: "Raster", icon: "M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" },
                  { label: "Vector PDF", icon: "M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1.01.707.293l5.414 5.414a1 1.01.293.707V19a2 2 0 01-2 2z" }
                ].map((item, idx) => (
                  <span key={idx} className="flex items-center gap-2 px-4 py-2 rounded-2xl bg-white border border-slate-200 text-[10px] font-black uppercase tracking-widest text-slate-500 group-hover/zone:border-slate-300 transition-all">
                    <svg className="w-4 h-4 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={item.icon} />
                    </svg>
                    {item.label}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Features Section */}
      <div className="mt-32 grid md:grid-cols-3 gap-8">
        {[
          {
            title: "Neural Extraction",
            desc: "Proprietary AI models segment walls, doors, and furniture with pixel-perfect accuracy.",
            icon: "M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z",
            color: "text-blue-400",
            bg: "bg-blue-500/10"
          },
          {
            title: "Geometric Snapping",
            desc: "Intelligent vectorization engine enforces orthogonality and clean intersections.",
            icon: "M4 5a1 1 0 011-1h14a1 1 0 011 1v2a1 1 0 01-1 1H5a1 1 0 01-1-1V5zM4 13a1 1 0 011-1h6a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1v-6zM16 13a1 1 0 011-1h2a1 1 0 011 1v6a1 1 0 01-1 1h-2a1 1 0 01-1-1v-6z",
            color: "text-cyan-400",
            bg: "bg-cyan-500/10"
          },
          {
            title: "Industry Standards",
            desc: "Exported DXF files follow standard layering conventions for immediate CAD use.",
            icon: "M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z",
            color: "text-violet-400",
            bg: "bg-violet-500/10"
          }
        ].map((f, i) => (
          <div key={i} className="glass-card p-10 group/feat">
            <div className={`w-16 h-16 ${f.bg} rounded-3xl flex items-center justify-center mb-8 group-hover/feat:scale-110 group-hover/feat:shadow-xl group-hover/feat:shadow-blue-500/5 transition-all duration-500`}>
              <svg className={`w-8 h-8 ${f.color}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d={f.icon} />
              </svg>
            </div>
            <h3 className="text-xl font-black text-slate-800 mb-4 tracking-tight uppercase tracking-[0.05em]">{f.title}</h3>
            <p className="text-slate-600 leading-relaxed text-sm font-medium">
              {f.desc}
            </p>
          </div>
        ))}
      </div>

      {/* How It Works */}
      <div className="mt-40">
        <div className="text-center mb-16">
          <h2 className="text-3xl font-bold mb-4 tracking-tight text-slate-800">The Precision Workflow</h2>
          <p className="text-slate-500">Step-by-step conversion from raster to vector.</p>
        </div>
        <div className="relative">
          {/* Connection Line */}
          <div className="hidden md:block absolute top-12 left-1/2 transform -translate-x-1/2 w-4/5 h-0.5 bg-gradient-to-r from-blue-500/20 via-cyan-500/20 to-violet-500/20" />

          <div className="grid md:grid-cols-4 gap-8">
            {[
              { step: "01", title: "Ingest", desc: "Native PDF or raster image scan.", icon: "M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12", color: "blue" },
              { step: "02", title: "Analyze", desc: "AI identifies architectural features.", icon: "M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.754-.988-2.386l-.548-.547z", color: "cyan" },
              { step: "03", title: "Refine", desc: "Automated geometric repair.", icon: "M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z", color: "blue" },
              { step: "04", title: "Export", desc: "CAD-ready layered DXF output.", icon: "M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4", color: "violet" },
            ].map((item, i) => (
              <div key={i} className="text-center relative z-10 group">
                <div className={`w-24 h-24 mx-auto mb-6 bg-white border border-slate-200 rounded-3xl flex items-center justify-center shadow-md relative overflow-hidden group-hover:border-${item.color}-500/30 transition-colors duration-500`}>
                  <div className={`absolute inset-0 bg-gradient-to-br from-${item.color}-500/5 to-transparent opacity-0 group-hover:opacity-100 transition-opacity`}></div>
                  <span className="text-3xl font-black text-slate-100 absolute -bottom-2 -right-2 select-none group-hover:text-slate-50 transition-colors uppercase">{item.step}</span>
                  <svg className={`w-10 h-10 text-slate-400 group-hover:text-${item.color}-600 transition-colors duration-500`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d={item.icon} />
                  </svg>
                </div>
                <h3 className="font-bold text-lg mb-2 tracking-tight text-slate-800 group-hover:text-blue-600 transition-colors">{item.title}</h3>
                <p className="text-sm text-slate-500 max-w-[160px] mx-auto leading-relaxed">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

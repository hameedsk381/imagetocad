"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, JobStatus, Geometry, ConversionReport } from "@/lib/api";

const stepNames: Record<string, string> = {
    preprocess_image: "Preprocessing",
    detect_features: "Neural Detection",
    run_ocr_extraction: "OCR Extraction",
    vectorize_geometry: "Vectorization",
    calibrate_scale: "Scale Calibration",
    validate_and_repair: "QA Validation",
    build_dxf_export: "DXF Export",
    finalize_conversion: "Finalizing",
};

const layerColors: Record<string, string> = {
    "A-WALL": "#1e293b",
    "A-DOOR": "#ef4444",
    "A-WINDOW": "#3b82f6",
    "A-TEXT": "#ca8a04",
    "A-DIM": "#16a34a",
    "A-STAIR": "#9333ea",
};

export default function JobDetailPage() {
    const params = useParams();
    const router = useRouter();
    const jobId = params.id as string;

    const [status, setStatus] = useState<JobStatus | null>(null);
    const [geometry, setGeometry] = useState<Geometry | null>(null);
    const [report, setReport] = useState<ConversionReport | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [activeTab, setActiveTab] = useState<"preview" | "logs" | "report">("preview");
    const [mounted, setMounted] = useState(false);

    useEffect(() => {
        setMounted(true);
    }, []);

    // Scale calibration state
    const [isCalibrating, setIsCalibrating] = useState(false);
    const [calibrationPoints, setCalibrationPoints] = useState<number[][]>([]);
    const [calibrationDistance, setCalibrationDistance] = useState("");
    const [calibrationUnit, setCalibrationUnit] = useState("feet");

    // Layer visibility
    const [visibleLayers, setVisibleLayers] = useState<Record<string, boolean>>({
        "A-WALL": true,
        "A-DOOR": true,
        "A-WINDOW": true,
        "A-TEXT": true,
        "A-DIM": true,
        "A-STAIR": true,
    });

    // Canvas ref for drawing
    const canvasRef = useRef<HTMLCanvasElement>(null);
    const imageRef = useRef<HTMLImageElement | null>(null);

    // Load job status
    const loadStatus = useCallback(async () => {
        try {
            const result = await api.getJobStatus(jobId);
            setStatus(result);

            // Check if we need to poll
            if (["pending", "preprocess", "detect", "ocr", "vectorize", "scale", "build_dxf", "validate", "repair"].includes(result.status)) {
                setTimeout(loadStatus, 2000);
            }

            // Load geometry if available
            if (["completed", "needs_review", "awaiting_input"].includes(result.status)) {
                const geoResult = await api.getJobGeometry(jobId);
                if (geoResult.geometry) {
                    setGeometry(geoResult.geometry);
                }
            }

            // Load report if completed
            if (result.status === "completed" || result.status === "needs_review") {
                try {
                    const reportResult = await api.getReport(jobId);
                    setReport(reportResult);
                } catch (e) {
                    // Report might not be available yet
                }
            }

            setLoading(false);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to load job");
            setLoading(false);
        }
    }, [jobId]);

    useEffect(() => {
        loadStatus();
    }, [loadStatus]);

    // Start pipeline
    const handleStartPipeline = async () => {
        try {
            await api.startPipeline(jobId);
            loadStatus();
        } catch (err) {
            alert(err instanceof Error ? err.message : "Failed to start pipeline");
        }
    };

    // Retry pipeline
    const handleRetry = async () => {
        try {
            await api.retryPipeline(jobId);
            loadStatus();
        } catch (err) {
            alert(err instanceof Error ? err.message : "Failed to retry pipeline");
        }
    };

    // Submit scale calibration
    const handleSubmitCalibration = async () => {
        if (calibrationPoints.length !== 2 || !calibrationDistance) {
            alert("Please select two points and enter a distance");
            return;
        }

        const distance = parseFloat(calibrationDistance);
        if (isNaN(distance) || distance <= 0) {
            alert("Please enter a valid distance");
            return;
        }

        try {
            await api.submitScaleCalibration(
                jobId,
                calibrationPoints[0],
                calibrationPoints[1],
                distance,
                calibrationUnit
            );
            setIsCalibrating(false);
            setCalibrationPoints([]);
            loadStatus();
        } catch (err) {
            alert(err instanceof Error ? err.message : "Failed to submit calibration");
        }
    };

    // Handle canvas click for calibration
    const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
        if (!isCalibrating) return;
        if (calibrationPoints.length >= 2) return;

        const canvas = canvasRef.current;
        if (!canvas) return;

        const rect = canvas.getBoundingClientRect();
        const x = ((e.clientX - rect.left) / rect.width) * canvas.width;
        const y = ((e.clientY - rect.top) / rect.height) * canvas.height;

        setCalibrationPoints([...calibrationPoints, [x, y]]);
    };

    // Draw geometry overlay
    useEffect(() => {
        const canvas = canvasRef.current;
        if (!canvas) return;

        const ctx = canvas.getContext("2d");
        if (!ctx) return;

        // Clear canvas
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Draw image if loaded
        if (imageRef.current) {
            ctx.drawImage(imageRef.current, 0, 0, canvas.width, canvas.height);
        }

        // Draw geometry
        if (geometry) {
            // Draw walls with confidence colors (Heatmap)
            if (visibleLayers["A-WALL"]) {
                geometry.walls.forEach((wall) => {
                    ctx.strokeStyle = wall.confidence > 0.8 ? "#1e293b" : wall.confidence > 0.5 ? "#ca8a04" : "#ef4444";
                    ctx.lineWidth = 3;
                    if (wall.polyline.length >= 2) {
                        ctx.beginPath();
                        ctx.moveTo(wall.polyline[0][0], wall.polyline[0][1]);
                        for (let i = 1; i < wall.polyline.length; i++) {
                            ctx.lineTo(wall.polyline[i][0], wall.polyline[i][1]);
                        }
                        ctx.stroke();
                    }
                });
            }

            // Draw other layers normally... (abbreviated)
        }

        // Draw calibration points
        if (calibrationPoints.length > 0) {
            ctx.fillStyle = "#22d3ee";
            calibrationPoints.forEach((point) => {
                ctx.beginPath();
                ctx.arc(point[0], point[1], 8, 0, Math.PI * 2);
                ctx.fill();
            });

            // Draw line between points
            if (calibrationPoints.length === 2) {
                ctx.strokeStyle = "#22d3ee";
                ctx.lineWidth = 2;
                ctx.setLineDash([5, 5]);
                ctx.beginPath();
                ctx.moveTo(calibrationPoints[0][0], calibrationPoints[0][1]);
                ctx.lineTo(calibrationPoints[1][0], calibrationPoints[1][1]);
                ctx.stroke();
                ctx.setLineDash([]);
            }
        }
    }, [geometry, visibleLayers, calibrationPoints]);

    // Load preview image
    useEffect(() => {
        if (status?.preview_url) {
            const img = new Image();
            img.crossOrigin = "anonymous";
            img.onload = () => {
                imageRef.current = img;
                const canvas = canvasRef.current;
                if (canvas) {
                    canvas.width = img.width;
                    canvas.height = img.height;
                }
            };
            img.src = status.preview_url;
        }
    }, [status?.preview_url]);

    if (loading) {
        return (
            <div className="max-w-6xl mx-auto px-6">
                <div className="text-center py-20">
                    <div className="w-16 h-16 mx-auto mb-4 bg-gradient-to-br from-blue-500 to-cyan-500 rounded-2xl flex items-center justify-center animate-pulse">
                        <svg className="w-8 h-8 text-white animate-spin" fill="none" viewBox="0 0 24 24">
                            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"></path>
                        </svg>
                    </div>
                    <p className="text-neutral-400">Loading job...</p>
                </div>
            </div>
        );
    }

    if (error || !status) {
        return (
            <div className="max-w-6xl mx-auto px-6">
                <div className="text-center py-20">
                    <div className="glass-card p-6 max-w-md mx-auto">
                        <p className="text-red-400 mb-4">{error || "Job not found"}</p>
                        <button onClick={() => router.push("/jobs")} className="btn btn-primary">
                            Back to Jobs
                        </button>
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="max-w-7xl mx-auto px-6 pt-10 pb-20">
            {/* Header */}
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-8 mb-12 animate-fade-in">
                <div className="space-y-4">
                    <button
                        onClick={() => router.push("/jobs")}
                        className="group flex items-center gap-2 text-[10px] font-black uppercase tracking-[0.2em] text-slate-500 hover:text-blue-400 transition-all"
                    >
                        <svg className="w-4 h-4 group-hover:-translate-x-1 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M15 19l-7-7 7-7" />
                        </svg>
                        Back to Workspace
                    </button>
                    <div className="flex flex-wrap items-center gap-4">
                        <h1 className="text-4xl md:text-5xl font-black tracking-tight text-slate-800 m-0">
                            Extraction <span className="text-gradient-primary">Pipeline</span>
                        </h1>
                        <div className="px-3 py-1 rounded-full bg-slate-100 border border-slate-200 flex items-center gap-2">
                            <div className="w-1.5 h-1.5 rounded-full bg-blue-600 animate-pulse" />
                            <span className="text-[10px] font-mono font-bold text-slate-500 uppercase tracking-widest">
                                ID: {mounted ? jobId.slice(0, 8) : "..."}
                            </span>
                        </div>
                    </div>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                    {status.status === "pending" && (
                        <button onClick={handleStartPipeline} className="btn-primary group relative overflow-hidden">
                            <span className="relative flex items-center gap-2">
                                <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                </svg>
                                Execute Pipeline
                            </span>
                        </button>
                    )}

                    {(status.status === "failed" || status.status === "needs_review") && (
                        <button onClick={handleRetry} className="btn-secondary flex items-center gap-2">
                            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                            </svg>
                            Re-run Analysis
                        </button>
                    )}

                    {(status.status === "completed" || status.status === "needs_review") && (
                        <a href={api.getDownloadUrl(jobId)} className="btn-primary flex items-center gap-2">
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                            </svg>
                            Export DXF
                        </a>
                    )}
                </div>
            </div>

            <div className="grid lg:grid-cols-12 gap-10">
                {/* Main Content Area */}
                <div className="lg:col-span-9 space-y-10">
                    {/* Hero Status Card */}
                    <div className="glass-card relative overflow-hidden group">
                        <div className="absolute top-0 left-0 w-full h-1 bg-slate-100">
                            <div
                                className="h-full bg-linear-to-r from-blue-600 to-cyan-500 transition-all duration-1000 ease-out shadow-[0_0_20px_rgba(37,99,235,0.2)]"
                                style={{ width: `${status.progress_percent}%` }}
                            />
                        </div>

                        <div className="p-10">
                            <div className="flex flex-col md:flex-row md:items-center justify-between gap-8">
                                <div className="flex items-center gap-8">
                                    <div className="relative w-24 h-24 flex-shrink-0">
                                        <svg className="w-full h-full -rotate-90" viewBox="0 0 100 100">
                                            <circle className="text-slate-100" strokeWidth="8" stroke="currentColor" fill="transparent" r="40" cx="50" cy="50" />
                                            <circle
                                                className="text-blue-600 transition-all duration-1000 ease-out"
                                                strokeWidth="8"
                                                strokeDasharray={251.2}
                                                strokeDashoffset={251.2 * (1 - status.progress_percent / 100)}
                                                strokeLinecap="round"
                                                stroke="currentColor"
                                                fill="transparent"
                                                r="40" cx="50" cy="50"
                                            />
                                        </svg>
                                        <div className="absolute inset-0 flex items-center justify-center">
                                            <span className="text-2xl font-black text-slate-800">{status.progress_percent}%</span>
                                        </div>
                                    </div>
                                    <div>
                                        <div className="flex items-center gap-3 mb-2">
                                            <div className="px-2 py-0.5 rounded bg-blue-50 text-[10px] font-black uppercase tracking-widest text-blue-600 border border-blue-100">
                                                Neural Engine State
                                            </div>
                                            <span className={`w-2 h-2 rounded-full ${status.status === 'completed' ? 'bg-green-500' : 'bg-blue-600 animate-pulse'}`}></span>
                                        </div>
                                        <h2 className="text-3xl font-black tracking-tight text-slate-800 uppercase m-0">
                                            {status.current_step ? stepNames[status.current_step] || status.current_step : "Initialization"}
                                        </h2>
                                        <p className="text-slate-500 text-sm font-medium mt-2 leading-relaxed max-w-lg">
                                            {status.status === 'completed' ? "Neural extraction cycle completed. Geometric data is ready for export." : "The AI model is currently extracting architectural features from the raster stream..."}
                                        </p>
                                    </div>
                                </div>
                                <div className="flex items-center gap-4">
                                    <div className="text-right">
                                        <p className="text-[10px] font-bold text-slate-500 uppercase tracking-widest mb-2">System Status</p>
                                        <span className={`px-3 py-1 rounded-full text-[10px] font-black uppercase tracking-tighter ${status.status === "completed" ? "bg-green-500/10 text-green-400 border border-green-500/20" :
                                            status.status === "failed" ? "bg-red-500/10 text-red-400 border border-red-500/20" :
                                                status.status === "awaiting_input" ? "bg-amber-500/10 text-amber-400 border border-amber-500/20" :
                                                    "bg-blue-500/10 text-blue-400 border border-blue-500/20"
                                            }`}>
                                            {status.status.replace("_", " ")}
                                        </span>
                                    </div>
                                </div>
                            </div>

                            {status.error && (
                                <div className="mt-8 p-5 bg-red-500/5 border border-red-500/10 rounded-3xl text-red-400 text-xs font-medium flex items-start gap-4">
                                    <div className="w-8 h-8 rounded-xl bg-red-500/10 flex items-center justify-center flex-shrink-0">
                                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                                        </svg>
                                    </div>
                                    <div className="flex-1 pt-1 leading-relaxed">
                                        <p className="font-bold text-red-300 mb-1 uppercase tracking-widest">Process Termination Error</p>
                                        {status.error}
                                    </div>
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Interactive Section */}
                    <div className="glass-card overflow-hidden">
                        <div className="flex border-b border-slate-100 bg-slate-50 p-1">
                            {[
                                { id: "preview", label: "Neural Preview", icon: "M15 12a3 3 0 11-6 0 3 3 0 016 0z" },
                                { id: "report", label: "Analytics", icon: "M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 002 2h2a2 2 0 002-2" },
                                { id: "logs", label: "System Logs", icon: "M4 6h16M4 12h16M4 18h7" }
                            ].map((tab) => (
                                <button
                                    key={tab.id}
                                    onClick={() => setActiveTab(tab.id as typeof activeTab)}
                                    className={`group flex items-center gap-3 py-4 px-10 text-[10px] font-black uppercase tracking-[0.2em] transition-all rounded-2xl relative overflow-hidden ${activeTab === tab.id
                                        ? "text-blue-700 bg-white shadow-sm ring-1 ring-slate-200"
                                        : "text-slate-500 hover:text-slate-700 hover:bg-white/50"
                                        }`}
                                >
                                    <svg className={`w-4 h-4 transition-transform duration-300 ${activeTab === tab.id ? "scale-110" : "group-hover:scale-110"}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={tab.icon} />
                                    </svg>
                                    {tab.label}
                                </button>
                            ))}
                        </div>

                        <div className="p-8">
                            {activeTab === "preview" && (
                                <div className="space-y-6">
                                    {/* Scale Calibration Alert */}
                                    {status.needs_user_input && status.user_input_type === "scale" && (
                                        <div className="p-6 bg-blue-50 border border-blue-100 rounded-3xl animate-fade-in">
                                            <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
                                                <div>
                                                    <h3 className="text-xl font-bold text-blue-700 mb-1">Human Intelligence Required</h3>
                                                    <p className="text-blue-900/60 text-sm max-w-xl">
                                                        Identify two points on the floor plan and verify their real-world measurement to calibrate the coordinate system.
                                                    </p>
                                                </div>
                                                <button
                                                    onClick={() => {
                                                        setIsCalibrating(!isCalibrating);
                                                        setCalibrationPoints([]);
                                                    }}
                                                    className={`btn ${isCalibrating ? "btn-primary shadow-[0_0_20px_rgba(34,211,238,0.4)]" : "btn-secondary"}`}
                                                >
                                                    {isCalibrating ? "Awaiting Point Selection..." : "Start Calibration"}
                                                </button>
                                            </div>

                                            {isCalibrating && calibrationPoints.length === 2 && (
                                                <div className="mt-6 p-4 bg-white border border-slate-200 rounded-2xl flex flex-wrap items-center gap-4 animate-fade-in">
                                                    <div className="flex-1 min-w-[200px]">
                                                        <label className="text-[10px] font-bold text-slate-500 uppercase block mb-1">Linear Distance</label>
                                                        <input
                                                            type="number"
                                                            value={calibrationDistance}
                                                            onChange={(e) => setCalibrationDistance(e.target.value)}
                                                            placeholder="0.00"
                                                            className="input bg-slate-50 border-slate-200 text-slate-800"
                                                        />
                                                    </div>
                                                    <div className="w-32">
                                                        <label className="text-[10px] font-bold text-slate-500 uppercase block mb-1">Unit</label>
                                                        <select
                                                            value={calibrationUnit}
                                                            onChange={(e) => setCalibrationUnit(e.target.value)}
                                                            className="input bg-slate-50 border-slate-200 text-slate-800"
                                                        >
                                                            <option value="feet">Feet (ft)</option>
                                                            <option value="meters">Meters (m)</option>
                                                        </select>
                                                    </div>
                                                    <div className="flex gap-2 self-end">
                                                        <button onClick={handleSubmitCalibration} className="btn btn-primary px-6">Submit</button>
                                                        <button onClick={() => setIsCalibrating(false)} className="btn btn-secondary px-6">Cancel</button>
                                                    </div>
                                                </div>
                                            )}
                                        </div>
                                    )}

                                    {/* Canvas Viewport */}
                                    <div className="relative group/canvas">
                                        <div className="canvas-container bg-slate-100 border border-slate-200 shadow-2xl rounded-3xl overflow-hidden ring-1 ring-slate-200/50 relative">
                                            <canvas
                                                ref={canvasRef}
                                                onClick={handleCanvasClick}
                                                className={`transition-opacity duration-300 ${isCalibrating ? "cursor-crosshair" : "cursor-default"}`}
                                            />
                                            {!status.preview_url && (
                                                <div className="absolute inset-0 flex flex-col items-center justify-center bg-white/60 backdrop-blur-sm z-20">
                                                    <div className="relative">
                                                        <div className="w-32 h-32 rounded-full border border-blue-500/10 animate-[ping_3s_infinite]" />
                                                        <div className="absolute inset-0 w-32 h-32 rounded-full border border-blue-500/20 animate-[pulse_2s_infinite]" />
                                                        <div className="absolute inset-0 flex items-center justify-center">
                                                            <div className="w-12 h-12 rounded-full border-2 border-t-blue-600 border-r-transparent border-b-transparent border-l-transparent animate-spin" />
                                                        </div>
                                                    </div>
                                                    <div className="mt-10 text-center">
                                                        <p className="text-xs uppercase tracking-[0.3em] font-black text-blue-700 mb-2">Establishing Neural Link</p>
                                                        <p className="text-[10px] text-slate-500 font-medium max-w-[200px] leading-relaxed">Awaiting visual geometry stream from the extraction engine...</p>
                                                    </div>
                                                </div>
                                            )}
                                        </div>

                                        {/* Floating Toolbar for Manual Correction */}
                                        <div className="absolute top-4 left-4 flex flex-col gap-2 z-30">
                                            {[
                                                { id: 'select', icon: 'M15.232 5.232l3.536 3.536m-2.036-5.036a2.5 2.5 0 113.536 3.536L6.5 21.036H3v-3.572L16.732 3.732z', label: 'Select' },
                                                { id: 'delete', icon: 'M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16', label: 'Delete' },
                                                { id: 'snap', icon: 'M13 10V3L4 14h7v7l9-11h-7z', label: 'Snap' },
                                                { id: 'redraw', icon: 'M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z', label: 'Redraw' }
                                            ].map(tool => (
                                                <button
                                                    key={tool.id}
                                                    className="w-10 h-10 rounded-xl bg-white/90 backdrop-blur-md border border-slate-200 shadow-lg flex items-center justify-center text-slate-600 hover:text-blue-600 hover:bg-white transition-all group relative"
                                                    title={tool.label}
                                                >
                                                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d={tool.icon} />
                                                    </svg>
                                                    <span className="absolute left-full ml-3 px-2 py-1 rounded bg-slate-800 text-white text-[10px] whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none uppercase tracking-widest font-black">
                                                        {tool.label}
                                                    </span>
                                                </button>
                                            ))}
                                        </div>

                                        {/* Overlay Controls */}
                                        {geometry && (
                                            <div className="absolute top-4 right-4 flex flex-col gap-2">
                                                <div className="p-2 bg-white/80 backdrop-blur-md rounded-2xl border border-slate-200 shadow-lg space-y-1">
                                                    {Object.keys(layerColors).map((layer) => (
                                                        <button
                                                            key={layer}
                                                            onClick={() => setVisibleLayers({
                                                                ...visibleLayers,
                                                                [layer]: !visibleLayers[layer]
                                                            })}
                                                            className={`flex items-center gap-2 p-2 rounded-xl transition-all w-full ${visibleLayers[layer] ? "bg-slate-100" : "opacity-30 hover:opacity-100"}`}
                                                        >
                                                            <div className="w-3 h-3 rounded-full" style={{ backgroundColor: layerColors[layer] }} />
                                                            <span className="text-[10px] font-bold uppercase tracking-tighter text-slate-800">{layer}</span>
                                                        </button>
                                                    ))}
                                                </div>
                                            </div>
                                        )}
                                    </div>
                                </div>
                            )}

                            {activeTab === "logs" && (
                                <div className="space-y-4">
                                    {status.steps.length === 0 ? (
                                        <div className="py-20 text-center text-slate-300">
                                            <p className="text-xs uppercase tracking-widest font-bold">System log is empty</p>
                                        </div>
                                    ) : (
                                        <div className="bg-slate-50 rounded-3xl p-6 font-mono text-sm border border-slate-100 max-h-[600px] overflow-y-auto">
                                            {status.steps.map((step, i) => (
                                                <div key={i} className="mb-8 last:mb-0">
                                                    <div className="flex items-center gap-3 mb-4">
                                                        <span className={`px-2 py-0.5 rounded text-[10px] font-black uppercase ${step.status === 'completed' ? 'bg-green-100 text-green-700' :
                                                            step.status === 'failed' ? 'bg-red-100 text-red-700' : 'bg-blue-100 text-blue-700'
                                                            }`}>
                                                            {step.status}
                                                        </span>
                                                        <span className="text-slate-800 font-bold">{stepNames[step.name] || step.name}</span>
                                                        <span className="text-slate-400 text-[10px] ml-auto">
                                                            {step.duration_seconds ? `EXECUTION_TIME: ${step.duration_seconds.toFixed(2)}s` : "STREAMING..."}
                                                        </span>
                                                    </div>
                                                    <div className="space-y-1 pl-4 border-l border-slate-100 ml-1">
                                                        {step.logs.map((log, j) => (
                                                            <div key={j} className="text-slate-500 text-xs py-1 flex gap-3">
                                                                <span className="text-slate-300">[{j.toString().padStart(3, '0')}]</span>
                                                                <span>{log}</span>
                                                            </div>
                                                        ))}
                                                    </div>
                                                </div>
                                            ))}
                                        </div>
                                    )}
                                </div>
                            )}

                            {activeTab === "report" && (
                                <div className="space-y-10 py-4">
                                    {report ? (
                                        <>
                                            <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
                                                {[
                                                    { label: "Walls Engine", val: report.walls_count, textColor: "text-slate-800", bgColor: "bg-slate-50" },
                                                    { label: "Detected Doors", val: report.doors_count, textColor: "text-rose-600", bgColor: "bg-rose-50" },
                                                    { label: "Window Segments", val: report.windows_count, textColor: "text-blue-600", bgColor: "bg-blue-50" },
                                                    { label: "Annotated Text", val: report.texts_count, textColor: "text-cyan-600", bgColor: "bg-cyan-50" }
                                                ].map((stat, i) => (
                                                    <div key={i} className={`${stat.bgColor} border border-slate-100 rounded-3xl p-8 hover:border-slate-200 transition-all group/stat cursor-default shadow-sm`}>
                                                        <p className={`text-4xl font-black mb-2 transition-transform group-hover/stat:scale-110 origin-left ${stat.textColor}`}>{stat.val}</p>
                                                        <p className="text-[10px] font-black text-slate-500 uppercase tracking-[0.2em]">{stat.label}</p>
                                                    </div>
                                                ))}
                                            </div>

                                            <div className="grid md:grid-cols-2 gap-8 mt-10">
                                                <div className="p-10 bg-blue-50 border border-blue-100 rounded-[2.5rem] relative overflow-hidden group/matrix shadow-sm">
                                                    <div className="absolute top-0 right-0 w-32 h-32 bg-blue-100/50 blur-3xl rounded-full translate-x-16 -translate-y-16 group-hover/matrix:bg-blue-200/50 transition-all" />
                                                    <h3 className="text-[10px] font-black uppercase tracking-[0.2em] text-blue-700 mb-8 flex items-center gap-3">
                                                        <div className="w-1.5 h-1.5 rounded-full bg-blue-600 shadow-[0_0_8px_rgba(37,99,235,0.4)]" />
                                                        Calibration Matrix
                                                    </h3>
                                                    <div className="space-y-6">
                                                        <div className="flex justify-between items-end border-b border-slate-100 pb-5">
                                                            <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest">Detection Method</p>
                                                            <p className="font-mono font-bold text-slate-700 uppercase tracking-tighter">{report.scale_method.replace('_', ' ')}</p>
                                                        </div>
                                                        <div className="flex justify-between items-end border-b border-slate-100 pb-5">
                                                            <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest">Resolution Factor</p>
                                                            <p className="font-mono font-bold text-blue-700 uppercase tracking-tighter">{report.scale_factor.toFixed(6)} PX/{report.scale_unit}</p>
                                                        </div>
                                                    </div>
                                                </div>

                                                <div className="p-10 bg-green-50 border border-green-100 rounded-[2.5rem] relative overflow-hidden group/qa shadow-sm">
                                                    <div className="absolute top-0 right-0 w-32 h-32 bg-green-100/50 blur-3xl rounded-full translate-x-16 -translate-y-16 group-hover/qa:bg-green-200/50 transition-all" />
                                                    <h3 className="text-[10px] font-black uppercase tracking-[0.2em] text-green-700 mb-8 flex items-center gap-3">
                                                        <div className="w-1.5 h-1.5 rounded-full bg-green-600 shadow-[0_0_8px_rgba(22,163,74,0.4)]" />
                                                        QA Repair Status
                                                    </h3>
                                                    <div className="space-y-6">
                                                        <div className="flex justify-between items-end border-b border-slate-100 pb-5">
                                                            <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest">Processing Cycles</p>
                                                            <p className="font-mono font-bold text-slate-700">{report.qa_iterations} ITER</p>
                                                        </div>
                                                        <div className="flex justify-between items-end border-b border-slate-100 pb-5">
                                                            <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest">Geometric Fixes</p>
                                                            <p className="font-mono font-bold text-green-700">+{report.issues_fixed} REPAIRED</p>
                                                        </div>
                                                    </div>
                                                </div>
                                            </div>
                                        </>
                                    ) : (
                                        <div className="py-20 text-center">
                                            <div className="w-16 h-16 mx-auto mb-6 bg-slate-50 rounded-3xl flex items-center justify-center border border-slate-100">
                                                <svg className="w-8 h-8 text-slate-300" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 002 2h2a2 2 0 002-2" />
                                                </svg>
                                            </div>
                                            <p className="text-xs uppercase tracking-widest font-black text-slate-400">Intelligence Report is being compiled</p>
                                        </div>
                                    )}
                                </div>
                            )}
                        </div>
                    </div>
                </div>

                {/* Sidebar Stats Area */}
                <div className="lg:col-span-3 space-y-8">
                    {/* Summary Card */}
                    <div className="glass-card p-8">
                        <div className="flex items-center justify-between mb-8">
                            <h3 className="text-[10px] font-black uppercase tracking-[0.2em] text-slate-500">Neural Census</h3>
                            <div className="w-1.5 h-1.5 rounded-full bg-blue-600 animate-pulse shadow-[0_0_8px_rgba(37,99,235,0.4)]" />
                        </div>
                        {geometry ? (
                            <div className="space-y-4">
                                {[
                                    { label: "Walls", val: geometry.walls.length, color: layerColors["A-WALL"] || "#fff", icon: "M19 21V5a2 2 0 00-2-2H7a2 2 0 00-2 2v16m14 0h2m-2 0h-5m-9 0H3m2 0h5M9 7h1m-1 4h1m4-4h1m-1 4h1m-5 10v-5a1 1 0 011-1h2a1 1 0 011 1v5m-4 0h4" },
                                    { label: "Doors", val: geometry.doors.length, color: layerColors["A-DOOR"] || "#f44", icon: "M8 11V7a4 4 0 118 0m-4 8v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2z" },
                                    { label: "Windows", val: geometry.windows.length, color: layerColors["A-WINDOW"] || "#44f", icon: "M9 17a2 2 0 01-2 2H5a2 2 0 01-2-2V7a2 2 0 012-2h2a2 2 0 012 2m0 10a2 2 0 002 2h2a2 2 0 002-2M9 7a2 2 0 012-2h2a2 2 0 012 2m0 10V7m0 10a2 2 0 002 2h2a2 2 0 002-2V7a2 2 0 00-2-2h-2a2 2 0 00-2 2" },
                                    { label: "Texts", val: geometry.texts.length, color: layerColors["A-TEXT"] || "#ff0", icon: "M7 8h10M7 12h4m1 8l-4-4H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-3l-4 4z" },
                                    { label: "Dimensions", val: geometry.dimensions.length, color: layerColors["A-DIM"] || "#0f0", icon: "M8 7h12m0 0l-4-4m4 4l-4 4m0 6H4m0 0l4 4m-4-4l4-4" }
                                ].map((census, i) => (
                                    <div key={i} className="flex items-center justify-between p-3 rounded-2xl hover:bg-slate-50 transition-all group/census cursor-default border border-transparent hover:border-slate-100">
                                        <div className="flex items-center gap-4">
                                            <div className="w-10 h-10 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-center group-hover/census:bg-white group-hover/census:border-slate-200 transition-all duration-300">
                                                <svg className="w-5 h-5" style={{ color: census.color }} fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d={census.icon} />
                                                </svg>
                                            </div>
                                            <div>
                                                <p className="text-[10px] font-black text-slate-500 uppercase tracking-widest transition-colors group-hover/census:text-slate-600">{census.label}</p>
                                                <p className="text-xl font-mono font-black text-slate-800">{census.val}</p>
                                            </div>
                                        </div>
                                        <div className="w-1.5 h-1.5 rounded-full transition-all group-hover/census:scale-150" style={{ backgroundColor: census.color, boxShadow: `0 0 15px ${census.color}` }} />
                                    </div>
                                ))}
                            </div>
                        ) : (
                            <div className="py-2 space-y-6">
                                {[1, 2, 3, 4, 5].map(i => (
                                    <div key={i} className="flex gap-4 items-center">
                                        <div className="w-10 h-10 rounded-xl bg-slate-50 animate-pulse" />
                                        <div className="flex-1 space-y-3">
                                            <div className="h-2 w-1/2 bg-slate-50 rounded-full animate-pulse" />
                                            <div className="h-4 w-1/4 bg-slate-50 rounded-full animate-pulse" />
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>

                    {/* Timeline Matrix */}
                    <div className="glass-card p-10">
                        <h3 className="text-[10px] font-black uppercase tracking-[0.2em] text-slate-500 mb-8">Execution Matrix</h3>
                        <div className="space-y-0 relative">
                            {/* Vertical Line Connector */}
                            <div className="absolute left-[1.45rem] top-4 bottom-4 w-[1px] bg-slate-100 z-0" />

                            {[
                                "preprocess_image",
                                "detect_features",
                                "run_ocr_extraction",
                                "vectorize_geometry",
                                "calibrate_scale",
                                "validate_and_repair",
                                "build_dxf_export",
                                "finalize_conversion",
                            ].map((stepName, idx) => {
                                const step = status.steps.find((s) => s.name === stepName);
                                const stepStatus = step?.status || "pending";

                                return (
                                    <div key={stepName} className={`relative flex items-center gap-5 p-3 rounded-2xl transition-all z-10 mb-2 last:mb-0 ${stepStatus === 'running' ? 'bg-blue-50 border border-blue-100 shadow-sm' :
                                        stepStatus === 'completed' ? 'opacity-100 hover:bg-slate-50' : 'opacity-40'
                                        }`}>
                                        <div className="relative flex-shrink-0">
                                            {stepStatus === "running" ? (
                                                <div className="w-6 h-6 rounded-full bg-white flex items-center justify-center ring-2 ring-blue-600 ring-offset-2 ring-offset-white">
                                                    <div className="w-2.5 h-2.5 rounded-full bg-blue-600 animate-pulse shadow-[0_0_12px_rgba(37,99,235,0.6)]" />
                                                </div>
                                            ) : stepStatus === "completed" ? (
                                                <div className="w-6 h-6 rounded-full bg-blue-600 flex items-center justify-center shadow-[0_0_15px_rgba(37,99,235,0.2)]">
                                                    <svg className="w-3.5 h-3.5 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={4} d="M5 13l4 4L19 7" />
                                                    </svg>
                                                </div>
                                            ) : stepStatus === "failed" ? (
                                                <div className="w-6 h-6 rounded-full bg-red-600 flex items-center justify-center">
                                                    <div className="w-2.5 h-2.5 rounded-full bg-white opacity-80" />
                                                </div>
                                            ) : (
                                                <div className="w-6 h-6 rounded-full border-2 border-slate-100 bg-slate-50" />
                                            )}
                                        </div>
                                        <div className="flex flex-col">
                                            <span className={`text-[10px] font-black uppercase tracking-widest ${stepStatus === 'running' ? 'text-blue-700' :
                                                stepStatus === 'completed' ? 'text-slate-800' : 'text-slate-400'
                                                }`}>
                                                {stepNames[stepName] || stepName}
                                            </span>
                                        </div>
                                    </div>
                                );
                            })}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}

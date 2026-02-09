"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { api, Job } from "@/lib/api";

const statusStyles: Record<string, string> = {
    pending: "bg-slate-100 text-slate-600 border-slate-200",
    preprocessing: "bg-blue-50 text-blue-600 border-blue-100",
    extracting: "bg-blue-50 text-blue-600 border-blue-100",
    vectorizing: "bg-blue-50 text-blue-600 border-blue-100",
    scaling: "bg-blue-50 text-blue-600 border-blue-100",
    building_cad: "bg-blue-50 text-blue-600 border-blue-100",
    qa_checking: "bg-blue-50 text-blue-600 border-blue-100",
    repairing: "bg-blue-50 text-blue-600 border-blue-100",
    awaiting_input: "bg-amber-50 text-amber-600 border-amber-100",
    completed: "bg-green-50 text-green-600 border-green-100",
    failed: "bg-red-50 text-red-600 border-red-100",
    needs_review: "bg-amber-50 text-amber-600 border-amber-100",
};

const statusLabels: Record<string, string> = {
    pending: "Pending",
    preprocessing: "Processing",
    extracting: "Extracting",
    vectorizing: "Vectorizing",
    scaling: "Scaling",
    building_cad: "Building CAD",
    qa_checking: "QA Check",
    repairing: "Repairing",
    awaiting_input: "Needs Input",
    completed: "Completed",
    failed: "Failed",
    needs_review: "Review",
};

export default function JobsPage() {
    const [jobs, setJobs] = useState<Job[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [mounted, setMounted] = useState(false);

    useEffect(() => {
        setMounted(true);
        loadJobs();
    }, []);

    const loadJobs = async () => {
        try {
            setLoading(true);
            const result = await api.listJobs();
            setJobs(result.jobs);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Failed to load jobs");
        } finally {
            setLoading(false);
        }
    };

    const handleDelete = async (jobId: string) => {
        if (!confirm("Are you sure you want to delete this job?")) return;

        try {
            await api.deleteJob(jobId);
            setJobs(jobs.filter(j => j.job_id !== jobId));
        } catch (err) {
            alert(err instanceof Error ? err.message : "Failed to delete job");
        }
    };

    const formatDate = (dateStr: string) => {
        const date = new Date(dateStr);
        return date.toLocaleDateString() + " " + date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    };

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
                    <p className="text-neutral-400">Loading jobs...</p>
                </div>
            </div>
        );
    }

    if (error) {
        return (
            <div className="max-w-6xl mx-auto px-6">
                <div className="text-center py-20">
                    <div className="glass-card p-6 max-w-md mx-auto">
                        <div className="w-16 h-16 mx-auto mb-4 bg-red-500/20 rounded-2xl flex items-center justify-center">
                            <svg className="w-8 h-8 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
                            </svg>
                        </div>
                        <p className="text-red-400 mb-4">{error}</p>
                        <button onClick={loadJobs} className="btn btn-primary">
                            Try Again
                        </button>
                    </div>
                </div>
            </div>
        );
    }

    return (
        <div className="max-w-6xl mx-auto px-6 pt-10 pb-20">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-10 mb-16 animate-fade-in pl-2 border-l-2 border-blue-500">
                <div>
                    <h1 className="text-5xl font-black text-slate-800 m-0 tracking-tighter uppercase">Workspace</h1>
                    <p className="text-slate-500 text-sm font-medium mt-2 tracking-wide uppercase">Neural Engineering Control Surface</p>
                </div>
                <Link href="/" className="btn-primary flex items-center gap-3">
                    <div className="w-5 h-5 rounded-full bg-white/20 flex items-center justify-center">
                        <svg className="w-3 h-3 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={4} d="M12 4v16m8-8H4" />
                        </svg>
                    </div>
                    New Extraction
                </Link>
            </div>

            {jobs.length === 0 ? (
                <div className="glass-card p-20 text-center animate-fade-in">
                    <div className="w-24 h-24 mx-auto mb-8 bg-blue-50 rounded-3xl flex items-center justify-center border border-blue-100">
                        <svg className="w-12 h-12 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                        </svg>
                    </div>
                    <h2 className="text-2xl font-bold mb-3 text-slate-800">No active extractions found</h2>
                    <p className="text-slate-500 mb-10 max-w-sm mx-auto">Upload a floor plan to begin the AI-powered vectorization process.</p>
                    <Link href="/" className="btn btn-primary px-10">
                        Start First Extraction
                    </Link>
                </div>
            ) : (
                <div className="grid gap-4">
                    {jobs.map((job, i) => (
                        <div
                            key={job.job_id}
                            className="glass-card p-5 group flex flex-col sm:flex-row items-center gap-6 hover:border-blue-500/30 transition-all duration-300 animate-fade-in"
                            style={{ animationDelay: `${i * 0.05}s` }}
                        >
                            {/* Preview Thumbnail */}
                            <div className="w-24 h-24 flex-shrink-0 bg-slate-100 rounded-2xl overflow-hidden border border-slate-200 relative group-hover:scale-105 transition-transform duration-500">
                                {job.preview_url ? (
                                    <img
                                        src={job.preview_url}
                                        alt={job.filename}
                                        className="w-full h-full object-cover group-hover:opacity-90 transition-opacity"
                                    />
                                ) : (
                                    <div className="w-full h-full flex items-center justify-center text-slate-300">
                                        <svg className="w-10 h-10" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                                        </svg>
                                    </div>
                                )}
                                <div className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-slate-900/10 to-transparent"></div>
                            </div>

                            {/* Job Info */}
                            <div className="flex-1 min-w-0">
                                <div className="flex flex-wrap items-center gap-4 mb-3">
                                    <h3 className="text-xl font-black text-slate-800 truncate tracking-tight uppercase tracking-[0.05em]">{job.filename}</h3>
                                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-black uppercase tracking-tighter border ${statusStyles[job.status] || "border-slate-200 text-slate-400"}`}>
                                        {statusLabels[job.status] || job.status}
                                    </span>
                                </div>
                                <div className="flex flex-wrap items-center gap-y-2 gap-x-6 text-sm">
                                    <div className="flex items-center gap-2 text-slate-500">
                                        <svg className="w-4 h-4 text-blue-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2-2v12a2 2 0 002 2z" />
                                        </svg>
                                        {mounted ? formatDate(job.created_at) : ""}
                                    </div>
                                    <div className="flex items-center gap-2 text-slate-500">
                                        <svg className="w-4 h-4 text-cyan-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
                                        </svg>
                                        <span className="uppercase text-[10px] font-bold tracking-widest">{job.input_type.replace("_", " ")}</span>
                                    </div>
                                </div>
                            </div>

                            {/* Actions */}
                            <div className="flex items-center gap-4">
                                <Link
                                    href={`/jobs/${job.job_id}`}
                                    className="btn-secondary py-2 px-6 text-[10px] uppercase tracking-widest font-black"
                                >
                                    Review
                                </Link>
                                {job.status === "completed" && (
                                    <a
                                        href={api.getDownloadUrl(job.job_id)}
                                        className="btn-primary py-2 px-6 text-[10px] uppercase tracking-widest font-black"
                                    >
                                        Export
                                    </a>
                                )}
                                <button
                                    onClick={() => handleDelete(job.job_id)}
                                    className="p-3 rounded-2xl border border-slate-200 bg-slate-50 text-slate-400 hover:text-red-500 hover:bg-red-50 hover:border-red-200 transition-all"
                                    title="Delete Permanently"
                                >
                                    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                                    </svg>
                                </button>
                            </div>
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}

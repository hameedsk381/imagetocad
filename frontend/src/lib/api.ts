/**
 * API client for Plan2CAD backend
 */

const API_BASE = "/api";

export interface Job {
    job_id: string;
    filename: string;
    status: string;
    created_at: string;
    input_type: string;
    preview_url?: string;
}

export interface JobStatus {
    job_id: string;
    status: string;
    current_step?: string;
    steps: PipelineStep[];
    progress_percent: number;
    error?: string;
    needs_user_input: boolean;
    user_input_type?: string;
    preview_url?: string;
    download_url?: string;
}

export interface PipelineStep {
    name: string;
    status: string;
    started_at?: string;
    completed_at?: string;
    duration_seconds?: number;
    logs: string[];
    error?: string;
}

export interface UploadResponse {
    job_id: string;
    filename: string;
    file_size: number;
    input_type: string;
    preview_url: string;
    message: string;
}

export interface ConversionReport {
    job_id: string;
    success: boolean;
    walls_count: number;
    doors_count: number;
    windows_count: number;
    texts_count: number;
    dimensions_count: number;
    scale_method: string;
    scale_factor: number;
    scale_unit: string;
    qa_iterations: number;
    issues_found: number;
    issues_fixed: number;
    remaining_warnings: string[];
    needs_manual_review: boolean;
    manual_review_reasons: string[];
}

export interface Geometry {
    walls: Wall[];
    doors: Door[];
    windows: Window[];
    texts: TextLabel[];
    dimensions: Dimension[];
    stairs: Stair[];
    scale_factor?: number;
    unit?: string;
}

export interface Wall {
    id: string;
    polyline: number[][];
    thickness?: number;
    confidence: number;
    layer: string;
}

export interface Door {
    id: string;
    bbox: number[];
    swing?: string;
    width?: number;
    confidence: number;
    layer: string;
}

export interface Window {
    id: string;
    bbox: number[];
    width?: number;
    confidence: number;
    layer: string;
}

export interface TextLabel {
    id: string;
    text: string;
    bbox: number[];
    confidence: number;
    layer: string;
}

export interface Dimension {
    id: string;
    raw: string;
    bbox: number[];
    confidence: number;
    layer: string;
}

export interface Stair {
    id: string;
    bbox: number[];
    step_count?: number;
    confidence: number;
    layer: string;
}

class APIClient {
    private baseUrl: string;

    constructor(baseUrl: string = API_BASE) {
        this.baseUrl = baseUrl;
    }

    private async request<T>(
        endpoint: string,
        options?: RequestInit
    ): Promise<T> {
        const res = await fetch(`${this.baseUrl}${endpoint}`, {
            ...options,
            headers: {
                "Content-Type": "application/json",
                ...options?.headers,
            },
        });

        if (!res.ok) {
            const error = await res.json().catch(() => ({ detail: res.statusText }));
            throw new Error(error.detail || "API request failed");
        }

        return res.json();
    }

    // Upload
    async uploadFile(file: File): Promise<UploadResponse> {
        const formData = new FormData();
        formData.append("file", file);

        const res = await fetch(`${this.baseUrl}/upload`, {
            method: "POST",
            body: formData,
        });

        if (!res.ok) {
            const error = await res.json().catch(() => ({ detail: res.statusText }));
            throw new Error(error.detail || "Upload failed");
        }

        return res.json();
    }

    // Pipeline
    async startPipeline(jobId: string): Promise<{ status: string; message: string }> {
        return this.request("/pipeline/run", {
            method: "POST",
            body: JSON.stringify({ job_id: jobId }),
        });
    }

    async submitScaleCalibration(
        jobId: string,
        point1: number[],
        point2: number[],
        distance: number,
        unit: string = "feet"
    ): Promise<{ status: string; message: string }> {
        return this.request("/pipeline/scale", {
            method: "POST",
            body: JSON.stringify({
                job_id: jobId,
                point1,
                point2,
                distance,
                unit,
            }),
        });
    }

    async retryPipeline(jobId: string): Promise<{ status: string; message: string }> {
        return this.request(`/pipeline/retry/${jobId}`, {
            method: "POST",
        });
    }

    // Status
    async getJobStatus(jobId: string): Promise<JobStatus> {
        return this.request(`/status/${jobId}`);
    }

    async getJobDetail(jobId: string): Promise<{
        metadata: Record<string, unknown>;
        report?: ConversionReport;
        preview_url?: string;
    }> {
        return this.request(`/status/${jobId}/detail`);
    }

    async getJobLogs(jobId: string): Promise<{ logs: { step: string; message: string }[] }> {
        return this.request(`/status/${jobId}/logs`);
    }

    async getJobGeometry(jobId: string): Promise<{ geometry: Geometry | null }> {
        return this.request(`/status/${jobId}/geometry`);
    }

    async listJobs(limit: number = 50, offset: number = 0): Promise<{ jobs: Job[]; total: number }> {
        return this.request(`/status?limit=${limit}&offset=${offset}`);
    }

    async deleteJob(jobId: string): Promise<{ message: string }> {
        return this.request(`/status/${jobId}`, {
            method: "DELETE",
        });
    }

    // Download
    getDownloadUrl(jobId: string, format: string = "dxf"): string {
        return `${this.baseUrl}/download/${jobId}?format=${format}`;
    }

    async getReport(jobId: string): Promise<ConversionReport> {
        return this.request(`/download/${jobId}/report`);
    }

    // Preview
    getPreviewUrl(jobId: string): string {
        return `${this.baseUrl}/preview/${jobId}`;
    }

    getPreprocessedUrl(jobId: string): string {
        return `${this.baseUrl}/preview/${jobId}/preprocessed`;
    }

    // Edit
    async deleteElement(
        jobId: string,
        elementType: string,
        elementId: string
    ): Promise<{ success: boolean; message: string }> {
        return this.request("/edit/delete", {
            method: "POST",
            body: JSON.stringify({
                job_id: jobId,
                element_type: elementType,
                element_id: elementId,
            }),
        });
    }

    async mergeWalls(
        jobId: string,
        wallIds: string[]
    ): Promise<{ success: boolean; message: string }> {
        return this.request("/edit/merge-walls", {
            method: "POST",
            body: JSON.stringify({
                job_id: jobId,
                wall_ids: wallIds,
            }),
        });
    }

    async snapPoint(
        jobId: string,
        wallId: string,
        pointIndex: number,
        targetPoint: number[]
    ): Promise<{ success: boolean; message: string }> {
        return this.request("/edit/snap-point", {
            method: "POST",
            body: JSON.stringify({
                job_id: jobId,
                wall_id: wallId,
                point_index: pointIndex,
                target_point: targetPoint,
            }),
        });
    }

    async redrawWall(
        jobId: string,
        points: number[][],
        wallId?: string
    ): Promise<{ success: boolean; message: string }> {
        return this.request("/edit/redraw-wall", {
            method: "POST",
            body: JSON.stringify({
                job_id: jobId,
                wall_id: wallId,
                points,
            }),
        });
    }

    async regenerateCad(jobId: string): Promise<{ success: boolean; message: string }> {
        return this.request(`/edit/regenerate-cad/${jobId}`, {
            method: "POST",
        });
    }
}

export const api = new APIClient();

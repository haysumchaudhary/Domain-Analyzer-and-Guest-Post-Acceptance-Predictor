import type {
  DriftResponse,
  FeedbackRequest,
  MetadataResponse,
  PredictRequest,
  PredictResponse,
  ScrapePreviewResponse,
  StatsResponse,
  WebsiteEvalRequest,
  WebsiteEvalResponse,
} from "./types";

const RAW_API_URL = process.env.NEXT_PUBLIC_API_URL?.trim();
const API_BASE = RAW_API_URL ? RAW_API_URL.replace(/\/+$/, "") : "/api";

async function parseError(response: Response): Promise<string> {
  const payload = await response.json().catch(() => null);
  if (payload && typeof payload.detail === "string") {
    return payload.detail;
  }
  return `API Error: ${response.status} ${response.statusText}`;
}

export async function evaluateWebsite(
  input: string | WebsiteEvalRequest
): Promise<WebsiteEvalResponse> {
  const body: WebsiteEvalRequest =
    typeof input === "string" ? { url: input } : input;
  const response = await fetch(`${API_BASE}/evaluate-website`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function predictPitch(
  payload: PredictRequest
): Promise<PredictResponse> {
  const response = await fetch(`${API_BASE}/predict`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function sendFeedback(payload: FeedbackRequest): Promise<void> {
  const response = await fetch(`${API_BASE}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
}

export async function fetchMetadata(): Promise<MetadataResponse> {
  const response = await fetch(`${API_BASE}/metadata`, {
    method: "GET",
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function fetchStats(): Promise<StatsResponse> {
  const response = await fetch(`${API_BASE}/stats`, {
    method: "GET",
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function fetchDrift(): Promise<DriftResponse> {
  const response = await fetch(`${API_BASE}/drift`, {
    method: "GET",
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

export async function scrapePreviewUrl(
  url: string
): Promise<ScrapePreviewResponse> {
  const response = await fetch(`${API_BASE}/scrape-preview`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!response.ok) {
    throw new Error(await parseError(response));
  }
  return response.json();
}

import axios from 'axios';
import type {
  DashboardResponse,
  ForecastRequest,
  ForecastResponse,
  RiskLevel,
} from '../types';

export const apiBaseUrl = (
  import.meta.env.VITE_API_BASE_URL || 'https://cybercrime-6dk3.onrender.com'
).replace(/\/+$/, '');

const api = axios.create({
  baseURL: apiBaseUrl,
  timeout: 60000,
});

function formatApiErrorDetail(raw: unknown): string {
  if (typeof raw === 'string') return raw;
  if (Array.isArray(raw)) {
    const msgs = raw
      .map((item) => {
        if (typeof item === 'string') return item;
        if (item && typeof item === 'object' && 'msg' in item) {
          return String((item as { msg?: unknown }).msg ?? '');
        }
        return JSON.stringify(item);
      })
      .filter(Boolean);
    if (msgs.length) return msgs.join('; ');
  }
  if (raw && typeof raw === 'object') {
    if ('msg' in raw) return String((raw as { msg?: unknown }).msg ?? '');
    if ('message' in raw) return String((raw as { message?: unknown }).message ?? '');
    return JSON.stringify(raw);
  }
  return '';
}

api.interceptors.response.use(
  (r) => r,
  (error) => {
    const rawDetail = error?.response?.data?.detail ?? error?.response?.data?.message;
    const detailMsg = formatApiErrorDetail(rawDetail);
    const message =
      detailMsg ||
      (error.code === 'ERR_NETWORK'
        ? 'Cannot connect to the API. Start the FastAPI server and check VITE_API_BASE_URL.'
        : error.message || 'Request failed.');
    return Promise.reject(new Error(message));
  }
);

function normalizeRiskLevel(level: unknown): RiskLevel {
  const s = String(level ?? 'Low').trim().toLowerCase();
  if (s === 'critical') return 'Critical';
  if (s === 'high') return 'High';
  if (s === 'medium' || s === 'moderate') return 'Moderate';
  return 'Low';
}

function monthsToPeriod(months: number): string {
  if (months <= 1) return '30 days';
  if (months === 3) return '90 days';
  if (months === 12) return '1 year';
  return `${months} months`;
}

function normalizeDashboardResponse(raw: any): DashboardResponse {
  if (raw && typeof raw.total_cases === 'number' && Array.isArray(raw.category_distribution)) {
    return raw as DashboardResponse;
  }

  const highRiskRaw = Array.isArray(raw?.high_risk_states) ? raw.high_risk_states : [];
  const riskByState: Record<string, RiskLevel> = {};
  const highRiskStates: string[] = [];

  for (const item of highRiskRaw) {
    if (typeof item === 'string') {
      highRiskStates.push(item);
    } else if (item && typeof item.state === 'string') {
      const level = normalizeRiskLevel(item.risk_level);
      riskByState[item.state] = level;
      if (level === 'High' || level === 'Critical' || level === 'Moderate') {
        highRiskStates.push(item.state);
      }
    }
  }

  const monthlyRaw = Array.isArray(raw?.monthly_trend) ? raw.monthly_trend : [];
  const yearlyRaw = Array.isArray(raw?.yearly_trend) ? raw.yearly_trend : [];
  const isYearlyOnly =
    monthlyRaw.length > 0 &&
    (monthlyRaw.length <= yearlyRaw.length || monthlyRaw.every((m: any) => Number(m.month) === 1));

  const monthly_trend: { month: string; actual?: number; predicted?: number }[] = monthlyRaw.map((m: any) => ({
    month: m.month && typeof m.month === 'string'
      ? m.month
      : isYearlyOnly
      ? String(m.year)
      : `${m.year}-${String(m.month).padStart(2, '0')}`,
    actual: Number(m.total_cases ?? m.actual ?? 0),
    predicted: m.predicted !== undefined ? Number(m.predicted) : undefined,
  }));

  const forecasted_cases = Number(raw?.forecasted_cases ?? raw?.summary?.total_cases ?? 0);
  if (monthly_trend.length > 0 && forecasted_cases > 0) {
    const lastIdx = monthly_trend.length - 1;
    const lastEntry = monthly_trend[lastIdx];
    if (lastEntry.predicted === undefined && lastEntry.actual !== undefined) {
      monthly_trend[lastIdx] = { ...lastEntry, predicted: lastEntry.actual };
    }
    const lastRaw = monthlyRaw[monthlyRaw.length - 1];
    let nextLabel = 'Forecast';
    if (isYearlyOnly && lastRaw?.year) {
      nextLabel = `${Number(lastRaw.year) + 1} (Proj)`;
    } else if (lastRaw?.year && lastRaw?.month) {
      const mNum = Number(lastRaw.month);
      const yNum = Number(lastRaw.year);
      const nextM = mNum === 12 ? 1 : mNum + 1;
      const nextY = mNum === 12 ? yNum + 1 : yNum;
      nextLabel = `${nextY}-${String(nextM).padStart(2, '0')}`;
    }
    monthly_trend.push({ month: nextLabel, predicted: forecasted_cases });
  }

  const yearly_stats = yearlyRaw.map((y: any) => ({
    year: String(y.year),
    cases: Number(y.total_cases ?? y.cases ?? 0),
  }));

  const topCategories = Array.isArray(raw?.top_categories) ? raw.top_categories : [];
  const category_distribution = topCategories.map((c: any) => ({
    category: String(c.category),
    cases: Number(c.total_cases ?? c.cases ?? 0),
  }));

  const topStates = Array.isArray(raw?.top_states) ? raw.top_states : [];
  const state_comparison = topStates.slice(0, 5).map((s: any) => ({
    state: String(s.state),
    cases: Number(s.total_cases ?? s.cases ?? 0),
    risk: riskByState[s.state] ?? 'Moderate',
  }));

  return {
    dataset_info: raw?.dataset_info,
    total_cases: Number(raw?.summary?.total_cases ?? raw?.total_cases ?? 0),
    forecasted_cases,
    growth_percent: Number(raw?.growth_percent ?? 0),
    high_risk_states:
      highRiskStates.length > 0
        ? highRiskStates
        : highRiskRaw.map((x: any) => (typeof x === 'string' ? x : x.state)).filter(Boolean),
    top_category: String(raw?.top_category ?? topCategories[0]?.category ?? 'N/A'),
    overall_risk: normalizeRiskLevel(raw?.overall_risk ?? highRiskRaw[0]?.risk_level),
    monthly_trend,
    yearly_stats,
    category_distribution,
    state_comparison,
    insights: Array.isArray(raw?.insights) ? raw.insights : [],
  };
}

function normalizeForecastResponse(raw: any, fallbackMonths: number): ForecastResponse {
  if (Array.isArray(raw?.trend)) {
    return {
      ...raw,
      horizon_months: raw.horizon_months ?? fallbackMonths,
      risk_level: normalizeRiskLevel(raw.risk_level),
    } as ForecastResponse;
  }

  const hist = Array.isArray(raw?.historical_series) ? raw.historical_series : [];
  const future = Array.isArray(raw?.forecast_series) ? raw.forecast_series : [];

  const trend: { period: string; actual?: number; predicted: number }[] = [];
  for (let i = 0; i < hist.length; i++) {
    const h = hist[i];
    const isLast = i === hist.length - 1;
    trend.push({
      period: String(h.period),
      actual: Number(h.actual ?? 0),
      // Bridge the last actual point so the predicted dashed line starts seamlessly
      predicted: (isLast && future.length > 0
        ? Number(h.actual ?? 0)
        : undefined) as unknown as number,
    });
  }

  for (const f of future) {
    trend.push({
      period: String(f.period),
      predicted: Number(f.predicted_cases ?? f.predicted ?? 0),
    });
  }

  return {
    state: String(raw?.state ?? ''),
    category: String(raw?.category ?? ''),
    horizon_months: Number(raw?.horizon_months ?? fallbackMonths),
    predicted_cases: Number(raw?.predicted_cases ?? 0),
    risk_score: Number(raw?.risk_score ?? 0),
    risk_level: normalizeRiskLevel(raw?.risk_level),
    explanation: String(
      raw?.explanation ||
        (raw?.model
          ? `Forecast generated with ${raw.model} (MAE: ${raw?.metrics?.mae ?? 'N/A'}, RMSE: ${raw?.metrics?.rmse ?? 'N/A'}).`
          : 'Forecast generated by the FastAPI ML service.')
    ),
    confidence_interval: raw?.confidence_interval,
    trend,
  };
}

function normalizeIntelligenceResponse(raw: any): { title: string; description: string }[] {
  if (Array.isArray(raw)) return raw;
  if (Array.isArray(raw?.insights)) return raw.insights;

  const items: { title: string; description: string }[] = [];
  if (Array.isArray(raw?.emerging_trends)) {
    for (const t of raw.emerging_trends) {
      items.push({ title: 'Emerging Threat Trend', description: String(t) });
    }
  }
  if (Array.isArray(raw?.preventive_insights)) {
    for (const p of raw.preventive_insights) {
      items.push({ title: 'Preventive Signal', description: String(p) });
    }
  }
  if (Array.isArray(raw?.high_risk_states)) {
    for (const s of raw.high_risk_states.slice(0, 5)) {
      items.push({
        title: `State Risk Alert · ${s.state}`,
        description: `Risk level: ${s.risk_level} (Score: ${s.risk_score}/100)`,
      });
    }
  }
  if (Array.isArray(raw?.unusual_patterns)) {
    for (const a of raw.unusual_patterns.slice(0, 5)) {
      items.push({
        title: `Anomaly Detected · ${a.state} (${a.category})`,
        description: String(a.explanation || `${a.cases_count} cases vs expected mean ${a.expected_mean}`),
      });
    }
  }
  return items;
}

export const apiService = {
  health: () => api.get<{ status: string; service?: string }>('/').then((r) => r.data),
  dashboard: () =>
    api.get('/api/dashboard').then((r) => normalizeDashboardResponse(r.data)),
  forecast: (params: ForecastRequest) =>
    api
      .get('/api/forecast', {
        params: {
          state: params.state,
          category: params.category,
          months: params.months,
          forecast_period: monthsToPeriod(params.months),
        },
      })
      .then((r) => normalizeForecastResponse(r.data, params.months)),
  categories: () =>
    api
      .get<string[] | { categories: string[] }>('/api/categories')
      .then((r) => (Array.isArray(r.data) ? r.data : r.data?.categories ?? [])),
  categoryDetails: () =>
    api
      .get('/api/categories')
      .then((r) => {
        if (Array.isArray(r.data?.details)) return r.data.details;
        const list = Array.isArray(r.data) ? r.data : r.data?.categories ?? [];
        return list.map((category: string) => ({ category }));
      }),
  states: () =>
    api
      .get<string[] | { states: string[] }>('/api/states')
      .then((r) => (Array.isArray(r.data) ? r.data : r.data?.states ?? [])),
  uploadDataset: (file: File) => {
    const d = new FormData();
    d.append('file', file);
    return api
      .post('/api/dataset/upload', d, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data);
  },
  datasetPreview: () => api.get('/api/dataset/preview').then((r) => r.data),
  predict: (payload: ForecastRequest & { historical_cases: number[] }) =>
    api
      .post('/api/predict', {
        state: payload.state,
        category: payload.category,
        months: payload.months,
        forecast_period: monthsToPeriod(payload.months),
        historical_cases: payload.historical_cases,
      })
      .then((r) => normalizeForecastResponse(r.data, payload.months)),
  risk: (state: string, category?: string) =>
    api
      .get(`/api/risk/${encodeURIComponent(state)}`, {
        params: category && category !== 'All' ? { category } : undefined,
      })
      .then((r) => r.data),
  riskMap: (category?: string) =>
    api
      .get('/api/risk-map', {
        params: category && category !== 'All' && category !== 'All categories' ? { category } : undefined,
      })
      .then((r) => r.data),
  intelligence: () =>
    api.get('/api/intelligence').then((r) => normalizeIntelligenceResponse(r.data)),
  recommendations: (state?: string, category?: string) =>
    api
      .get('/api/recommendations', {
        params: {
          ...(state && state !== 'All' ? { state } : {}),
          ...(category && category !== 'All' ? { category } : {}),
        },
      })
      .then((r) => {
        const list = Array.isArray(r.data) ? r.data : r.data?.recommendations ?? [];
        return list.map((item: any) => ({
          ...item,
          title: item.title || item.category,
          description:
            item.description ||
            item.message ||
            (Array.isArray(item.actions) ? item.actions.join(' • ') : ''),
        }));
      }),
  downloadReport: (kind: 'pdf' | 'csv') =>
    api.get(`/api/reports/${kind}`, { responseType: 'blob' }).then((r) => r.data),
  chatStatus: () =>
    api
      .get<{ ai_provider: string; gemini_enabled: boolean }>('/api/chat/status')
      .then((r) => r.data),
  chat: (
    question: string,
    history?: { role: 'user' | 'assistant'; text: string }[]
  ) =>
    api
      .post<{
        dataset_id?: number;
        dataset_name?: string;
        ai_provider?: string;
        gemini_enabled?: boolean;
        answer: string;
        matched_states?: string[];
        matched_category?: string | null;
        quick_links?: { label: string; to: string }[];
        follow_ups?: string[];
      }>('/api/chat', { question, history })
      .then((r) => r.data),
  checkEmail: (email: string) =>
    api
      .post<{ valid: boolean; is_google_domain: boolean; message: string }>(
        '/api/auth/check-email',
        { email }
      )
      .then((r) => r.data),
  verifyLogin: (payload: {
    email: string;
    firebase_uid?: string | null;
    display_name?: string | null;
    auth_provider: string;
    event_type: 'login' | 'signup' | 'login_failed';
    email_verified: boolean;
    id_token?: string | null;
    google_access_token?: string | null;
    client_error?: string | null;
  }) =>
    api
      .post<{
        recorded: boolean;
        is_valid: boolean;
        is_google_valid?: boolean;
        email_verified?: boolean;
        validation_status?: string;
        message?: string;
        log?: UserLoginLogItem;
      }>('/api/auth/verify-login', payload)
      .then((r) => r.data),
  loginLogs: (email?: string, uid?: string, limit = 20) =>
    api
      .get<{ count: number; logs: UserLoginLogItem[] }>('/api/auth/login-logs', {
        params: {
          ...(email ? { email } : {}),
          ...(uid ? { uid } : {}),
          limit,
        },
      })
      .then((r) => r.data),
};

export interface UserLoginLogItem {
  id: number;
  firebase_uid?: string | null;
  email: string;
  display_name?: string | null;
  auth_provider: string;
  event_type: string;
  email_verified: boolean;
  is_google_valid: boolean;
  validation_status: string;
  validation_notes?: string | null;
  ip_address?: string | null;
  logged_in_at?: string | null;
}

export default api;

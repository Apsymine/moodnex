export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";

const TOKEN_STORAGE_KEY = "moodnex_access_token";

export type InsightStatus = "open" | "in_progress" | "resolved" | "dismissed";

export type KpiSummary = {
  total_sessions: number;
  total_users: number;
  total_conversions: number;
  total_revenue: string;
  total_spend: string;
  average_conversion_rate: string;
  average_cpa: string;
  average_roas: string;
};

export type LocationPerformance = {
  location_id: string;
  location_name: string;
  city: string | null;
  country: string | null;
  sessions: number;
  conversions: number;
  revenue: string;
  spend: string;
  cpa: string;
  roas: string;
  conversion_rate: string;
};

export type DashboardOverview = {
  period_start: string | null;
  period_end: string | null;
  summary: KpiSummary;
  locations: LocationPerformance[];
};

export type Location = {
  id: string;
  tenant_id: string;
  name: string;
  brand: string | null;
  city: string | null;
  country: string | null;
  website: string | null;
  ga4_property_id: string | null;
  search_console_site_url: string | null;
  google_ads_customer_id: string | null;
  meta_account_id: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type LocationCreatePayload = {
  name: string;
  brand?: string | null;
  city?: string | null;
  country?: string | null;
  website?: string | null;
};

export type Ga4Property = {
  account_name: string;
  property_id: string;
  property_name: string;
};

export type SearchConsoleSite = {
  site_url: string;
  permission_level: string;
};

export type MetaAccount = {
  account_id: string;
  name: string;
  type: string;
  instagram_business_account?: {
    id?: string;
    name?: string;
    username?: string;
  } | null;
};

export type SearchConsoleDashboard = {
  status: "connected" | "not_connected";
  website?: {
    location_id: string;
    name: string;
    domain_url: string | null;
    search_console_site_url: string | null;
  };
  summary: {
    clicks: number;
    impressions: number;
    ctr: number;
    average_position: number;
  };
  top_queries: Array<Record<string, string | number>>;
  top_pages: Array<Record<string, string | number>>;
};

export type GoogleAdsDashboard = {
  status: "connected" | "connected_no_data" | "not_connected";
  summary: {
    impressions: number;
    clicks: number;
    spend: string | number;
    conversions: number;
    ctr: string | number;
    cpa: string | number;
    roas: string | number;
  };
  connected_locations: Array<{
    location_id: string;
    name: string;
    customer_id: string;
  }>;
  top_campaigns: Array<{
    campaign_name: string;
    platform?: string;
    impressions: number;
    clicks: number;
    spend: string | number;
    conversions: number;
    ctr: string | number;
    cpa: string | number;
    roas: string | number;
  }>;
};

export type Insight = {
  id: string;
  tenant_id: string;
  location_id: string | null;
  title: string;
  description: string;
  recommendation: string | null;
  priority: string;
  category: string | null;
  status: InsightStatus;
  generated_by: string;
  created_at: string;
};

export type StrategicAnalysis = {
  latest_connected_website_overview: Record<string, unknown>;
  executive_summary: Record<string, unknown>;
  traffic_analysis: Record<string, unknown>;
  conversion_analysis: Record<string, unknown>;
  revenue_analysis: Record<string, unknown>;
  location_insights: Array<Record<string, unknown>>;
  recommendations: Array<Record<string, unknown>>;
  automation_opportunities: Array<Record<string, unknown>>;
  predictive_insights: Record<string, unknown>;
  action_plan: Record<string, unknown>;
};

export type SiteAuditReport = {
  website: {
    location_id: string;
    name: string;
    domain_url: string | null;
    ga4_property_id: string;
    search_console_site_url: string | null;
    google_ads_customer_id: string | null;
    is_full_audit_ready: boolean;
  };
  period: {
    start_date: string;
    end_date: string;
    days: number;
  };
  kpis: {
    sessions: number;
    active_users: number;
    total_users: number;
    pageviews: number;
    engagement_rate: number;
    average_engagement_duration: string;
    event_count: number;
    conversions: number;
    total_revenue: number;
    conversion_rate: number;
  };
  traffic_by_channel: Array<Record<string, string>>;
  sessions_by_channel: Array<{ channel: string; sessions: number }>;
  countries: Array<Record<string, string>>;
  top_click_events: Array<Record<string, string>>;
  top_urls: Array<Record<string, string>>;
  search_console: {
    site_url: string;
    period: {
      start_date: string;
      end_date: string;
      days: number;
    };
    summary: {
      clicks: number;
      impressions: number;
      ctr: number;
      average_position: number;
    };
    top_queries: Array<Record<string, string | number>>;
    top_pages: Array<Record<string, string | number>>;
    countries: Array<Record<string, string | number>>;
    devices: Array<Record<string, string | number>>;
    daily: Array<Record<string, string | number>>;
  } | null;
  google_ads: {
    customer_id: string | null;
    summary: {
      impressions: number;
      clicks: number;
      spend: number;
      conversions: number;
      ctr: number;
      cpa: number;
      roas: number;
    };
    top_campaigns: Array<Record<string, string | number>>;
  } | null;
};

type LoginResponse = {
  access_token: string;
  token_type: string;
};

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getToken() {
  if (typeof window === "undefined") {
    return null;
  }

  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setToken(token: string) {
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearToken() {
  if (typeof window !== "undefined") {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

function redirectToLogin() {
  if (typeof window !== "undefined" && window.location.pathname !== "/login") {
    window.location.href = "/login";
  }
}

async function request<T>(path: string, options: RequestInit = {}, protectedRoute = true): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");

  if (protectedRoute) {
    const token = getToken();
    if (!token) {
      clearToken();
      redirectToLogin();
      throw new ApiError(401, "Authentication required");
    }
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers
  });

  if (response.status === 401) {
    clearToken();
    redirectToLogin();
  }

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      message = body.detail ?? message;
    } catch {
      // Keep the generic message when the backend returns no JSON body.
    }
    throw new ApiError(response.status, message);
  }

  return response.json() as Promise<T>;
}

export async function login(email: string, password: string) {
  const response = await request<LoginResponse>(
    "/auth/login",
    {
      method: "POST",
      body: JSON.stringify({ email, password })
    },
    false
  );

  setToken(response.access_token);
  return response;
}

export function fetchDashboardOverview() {
  return request<DashboardOverview>("/dashboard/overview");
}

export function fetchSearchConsoleDashboard(days = 30) {
  return request<SearchConsoleDashboard>(`/dashboard/search-console?days=${days}`);
}

export function fetchGoogleAdsDashboard() {
  return request<GoogleAdsDashboard>("/dashboard/google-ads");
}

export function fetchSiteAudit(days = 30, locationId?: string) {
  const params = new URLSearchParams({ days: String(days) });
  if (locationId) {
    params.set("location_id", locationId);
  }
  return request<SiteAuditReport>(`/dashboard/site-audit?${params.toString()}`);
}

export function fetchLocations() {
  return request<Location[]>("/locations");
}

export function createLocation(payload: LocationCreatePayload) {
  return request<Location>("/locations", {
    method: "POST",
    body: JSON.stringify(payload)
  });
}

export function getGoogleAuthUrl() {
  return request<{ auth_url: string }>("/integrations/google/auth-url");
}

export function getMetaAuthUrl() {
  return request<{ auth_url: string }>("/integrations/meta/auth-url");
}

export function listGa4Properties() {
  return request<Ga4Property[]>("/integrations/google/ga4-properties");
}

export function listSearchConsoleSites() {
  return request<SearchConsoleSite[]>("/integrations/google/search-console-sites");
}

export function listMetaAccounts() {
  return request<MetaAccount[]>("/integrations/meta/accounts");
}

export function connectLocationGa4(locationId: string, propertyId: string) {
  return request<Location>(`/locations/${locationId}/connect-ga4`, {
    method: "POST",
    body: JSON.stringify({ ga4_property_id: propertyId })
  });
}

export function connectLocationSearchConsole(locationId: string, siteUrl: string) {
  return request<Location>(`/locations/${locationId}/connect-search-console`, {
    method: "POST",
    body: JSON.stringify({ site_url: siteUrl })
  });
}

export function connectLocationGoogleAds(locationId: string, customerId: string) {
  return request<Location>(`/locations/${locationId}/connect-google-ads`, {
    method: "POST",
    body: JSON.stringify({ customer_id: customerId })
  });
}

export function connectLocationMeta(locationId: string, accountId: string) {
  return request<Location>(`/locations/${locationId}/connect-meta`, {
    method: "POST",
    body: JSON.stringify({ account_id: accountId })
  });
}

export function syncLocationGa4(locationId: string, days = 30) {
  return request<{ status: string; days_imported: number }>(`/locations/${locationId}/sync-ga4`, {
    method: "POST",
    body: JSON.stringify({ days })
  });
}

export function syncLocationGoogleAds(locationId: string, days = 30) {
  return request<{ status: string; rows_imported: number }>(`/locations/${locationId}/sync-google-ads`, {
    method: "POST",
    body: JSON.stringify({ days })
  });
}

export function syncLocationMetaSocial(locationId: string, days = 30) {
  return request<{ status: string; rows_imported: number }>(`/locations/${locationId}/sync-meta-social`, {
    method: "POST",
    body: JSON.stringify({ days })
  });
}

export function fetchInsights() {
  return request<Insight[]>("/insights");
}

export function fetchStrategicAnalysis() {
  return request<StrategicAnalysis>("/insights/strategic-analysis");
}

export function generateInsights() {
  return request<{ generated_count: number; insights: Insight[] }>("/insights/generate", {
    method: "POST",
    body: JSON.stringify({ use_ai: false })
  });
}

export function generateGoogleSearchInsights(locationId?: string) {
  return request<{ generated_count: number; insights: Insight[] }>("/insights/generate", {
    method: "POST",
    body: JSON.stringify({ location_id: locationId ?? null, use_ai: false })
  });
}

export function updateInsightStatus(insightId: string, status: InsightStatus) {
  return request<Insight>(`/insights/${insightId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status })
  });
}

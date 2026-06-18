"use client";

import { useEffect, useMemo, useState } from "react";
import AppShell from "@/components/AppShell";
import KpiCard from "@/components/KpiCard";
import StatusBadge from "@/components/StatusBadge";
import {
  DashboardOverview,
  GoogleAdsDashboard,
  Insight,
  SearchConsoleDashboard,
  fetchDashboardOverview,
  fetchGoogleAdsDashboard,
  fetchInsights,
  fetchSearchConsoleDashboard,
  generateInsights
} from "@/lib/api";

function formatNumber(value: number) {
  return new Intl.NumberFormat("en-US").format(value);
}

function formatCurrency(value: string) {
  return new Intl.NumberFormat("en-US", {
    currency: "USD",
    maximumFractionDigits: 0,
    style: "currency"
  }).format(Number(value));
}

function formatPercent(value: string) {
  return `${(Number(value) * 100).toFixed(2)}%`;
}

function formatRatioPercent(value: number) {
  return `${(Number(value || 0) * 100).toFixed(2)}%`;
}

export default function DashboardPage() {
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [searchConsole, setSearchConsole] = useState<SearchConsoleDashboard | null>(null);
  const [googleAds, setGoogleAds] = useState<GoogleAdsDashboard | null>(null);
  const [insights, setInsights] = useState<Insight[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState("");

  async function loadDashboard() {
    setError("");
    const [overviewData, searchConsoleData, googleAdsData, insightsData] = await Promise.all([
      fetchDashboardOverview(),
      fetchSearchConsoleDashboard(),
      fetchGoogleAdsDashboard(),
      fetchInsights()
    ]);
    setOverview(overviewData);
    setSearchConsole(searchConsoleData);
    setGoogleAds(googleAdsData);
    setInsights(insightsData);
  }

  useEffect(() => {
    loadDashboard()
      .catch(() => setError("Unable to load dashboard data."))
      .finally(() => setIsLoading(false));
  }, []);

  async function handleGenerateInsights() {
    setIsGenerating(true);
    setError("");
    try {
      await generateInsights();
      setInsights(await fetchInsights());
    } catch {
      setError("Unable to generate insights right now.");
    } finally {
      setIsGenerating(false);
    }
  }

  const kpis = useMemo(() => {
    if (!overview) {
      return [];
    }

    const summary = overview.summary;
    return [
      { label: "Total sessions", value: formatNumber(summary.total_sessions) },
      { label: "Total users", value: formatNumber(summary.total_users) },
      { label: "Total conversions", value: formatNumber(summary.total_conversions) },
      { label: "Total revenue", value: formatCurrency(summary.total_revenue) },
      { label: "Total spend", value: formatCurrency(summary.total_spend) },
      { label: "Average CPA", value: formatCurrency(summary.average_cpa) },
      { label: "Average ROAS", value: `${Number(summary.average_roas).toFixed(2)}x` },
      { label: "Average conversion rate", value: formatPercent(summary.average_conversion_rate) }
    ];
  }, [overview]);

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <p className="eyebrow">Moodnex Intelligence</p>
          <h1>Marketing Intelligence Dashboard</h1>
          <p>Unified performance overview across all locations.</p>
        </div>
        <button className="primary-button" disabled={isGenerating} onClick={handleGenerateInsights}>
          {isGenerating ? "Generating..." : "Generate Insights"}
        </button>
      </div>

      {error ? <div className="alert">{error}</div> : null}

      {isLoading ? (
        <section className="loading-card">Loading dashboard...</section>
      ) : (
        <div className="dashboard-layout">
          <section className="dashboard-content">
            <section className="dashboard-source-section">
              <div className="section-heading source-heading">
                <div>
                  <p className="eyebrow">Analytics</p>
                  <h2>Google Analytics 4</h2>
                </div>
                <span>{overview?.period_start && overview.period_end ? `${overview.period_start} to ${overview.period_end}` : "Mock or synced data"}</span>
              </div>
              <div className="kpi-grid">
                {kpis.map((kpi) => (
                  <KpiCard key={kpi.label} label={kpi.label} value={kpi.value} />
                ))}
              </div>
            </section>

            <section className="dashboard-source-section">
              <div className="section-heading source-heading">
                <div>
                  <p className="eyebrow">Search Console</p>
                  <h2>Organic Search Performance</h2>
                </div>
                <span>{searchConsole?.status === "connected" ? searchConsole.website?.search_console_site_url : "Not connected"}</span>
              </div>
              {searchConsole?.status === "connected" ? (
                <>
                  <div className="kpi-grid search-kpi-grid">
                    <KpiCard label="Organic clicks" value={formatNumber(searchConsole.summary.clicks)} />
                    <KpiCard label="Impressions" value={formatNumber(searchConsole.summary.impressions)} />
                    <KpiCard label="CTR" value={formatRatioPercent(searchConsole.summary.ctr)} />
                    <KpiCard label="Avg position" value={searchConsole.summary.average_position.toFixed(1)} />
                  </div>
                  <div className="dashboard-two-column">
                    <section className="data-section">
                      <div className="section-heading">
                        <h2>Top Search Queries</h2>
                        <span>Top 10</span>
                      </div>
                      <div className="compact-list">
                        {searchConsole.top_queries.map((row) => (
                          <div key={String(row.query)}>
                            <strong>{String(row.query || "Unknown query")}</strong>
                            <span>
                              {formatNumber(Number(row.clicks))} clicks · {formatRatioPercent(Number(row.ctr))} CTR · pos{" "}
                              {Number(row.position || 0).toFixed(1)}
                            </span>
                          </div>
                        ))}
                      </div>
                    </section>
                    <section className="data-section">
                      <div className="section-heading">
                        <h2>Top Organic Pages</h2>
                        <span>Top 10</span>
                      </div>
                      <div className="compact-list">
                        {searchConsole.top_pages.map((row) => (
                          <div key={String(row.page)}>
                            <strong className="url-cell">{String(row.page || "Unknown page")}</strong>
                            <span>
                              {formatNumber(Number(row.clicks))} clicks · {formatNumber(Number(row.impressions))} impressions
                            </span>
                          </div>
                        ))}
                      </div>
                    </section>
                  </div>
                </>
              ) : (
                <div className="empty-state">Connect Search Console from Google Integration to unlock SEO performance.</div>
              )}
            </section>

            <section className="dashboard-source-section">
              <div className="section-heading source-heading">
                <div>
                  <p className="eyebrow">Google Ads</p>
                  <h2>Paid Acquisition Performance</h2>
                </div>
                <span>
                  {googleAds?.status === "not_connected"
                    ? "Not connected"
                    : `${googleAds?.connected_locations.length ?? 0} connected location(s)`}
                </span>
              </div>
              {googleAds && googleAds.status !== "not_connected" ? (
                <>
                  <div className="kpi-grid search-kpi-grid">
                    <KpiCard label="Ad spend" value={formatCurrency(String(googleAds.summary.spend))} />
                    <KpiCard label="Paid clicks" value={formatNumber(googleAds.summary.clicks)} />
                    <KpiCard label="Paid conversions" value={formatNumber(googleAds.summary.conversions)} />
                    <KpiCard label="Paid ROAS" value={`${Number(googleAds.summary.roas).toFixed(2)}x`} />
                  </div>
                  <div className="dashboard-two-column">
                    <section className="data-section">
                      <div className="section-heading">
                        <h2>Top Campaigns</h2>
                        <span>By spend</span>
                      </div>
                      <div className="compact-list">
                        {googleAds.top_campaigns.map((campaign) => (
                          <div key={`${campaign.platform ?? "google_ads"}-${campaign.campaign_name}`}>
                            <strong>{campaign.campaign_name}</strong>
                            <span>
                              {formatCurrency(String(campaign.spend))} · {formatNumber(campaign.clicks)} clicks ·{" "}
                              {Number(campaign.roas).toFixed(2)}x ROAS
                            </span>
                          </div>
                        ))}
                        {googleAds.top_campaigns.length === 0 ? (
                          <p className="empty-state">Google Ads is attached, but no campaign metrics are synced yet.</p>
                        ) : null}
                      </div>
                    </section>
                    <section className="data-section">
                      <div className="section-heading">
                        <h2>Connected Customers</h2>
                        <span>{googleAds.connected_locations.length}</span>
                      </div>
                      <div className="compact-list">
                        {googleAds.connected_locations.map((location) => (
                          <div key={location.location_id}>
                            <strong>{location.name}</strong>
                            <span>{location.customer_id}</span>
                          </div>
                        ))}
                      </div>
                    </section>
                  </div>
                </>
              ) : (
                <div className="empty-state">Connect Google Ads from Google Integration to unlock paid acquisition insights.</div>
              )}
            </section>

            <section className="data-section">
              <div className="section-heading">
                <h2>Locations performance</h2>
                <span>{overview?.locations.length ?? 0} locations</span>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Location</th>
                      <th>City</th>
                      <th>Sessions</th>
                      <th>Conversions</th>
                      <th>Revenue</th>
                      <th>CPA</th>
                      <th>ROAS</th>
                    </tr>
                  </thead>
                  <tbody>
                    {overview?.locations.map((location) => (
                      <tr key={location.location_id}>
                        <td>{location.location_name}</td>
                        <td>{[location.city, location.country].filter(Boolean).join(", ") || "—"}</td>
                        <td>{formatNumber(location.sessions)}</td>
                        <td>{formatNumber(location.conversions)}</td>
                        <td>{formatCurrency(location.revenue)}</td>
                        <td>{formatCurrency(location.cpa)}</td>
                        <td>{Number(location.roas).toFixed(2)}x</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </section>

          <aside className="insights-panel">
            <div className="section-heading">
              <h2>Latest insights</h2>
              <span>{insights.length}</span>
            </div>
            <div className="insight-list">
              {insights.slice(0, 6).map((insight) => (
                <article className="insight-card" key={insight.id}>
                  <div className="insight-card__top">
                    <strong>{insight.title}</strong>
                    <StatusBadge status={insight.status} />
                  </div>
                  <p>{insight.description}</p>
                </article>
              ))}
              {insights.length === 0 ? <p className="empty-state">No insights yet.</p> : null}
            </div>
          </aside>
        </div>
      )}
    </AppShell>
  );
}

"use client";

import { useEffect, useMemo, useState } from "react";
import AppShell from "@/components/AppShell";
import { ApiError, SiteAuditReport, fetchSiteAudit } from "@/lib/api";

function formatNumber(value: number | string | undefined) {
  return new Intl.NumberFormat("en-US").format(Number(value ?? 0));
}

function formatCurrency(value: number | string | undefined) {
  return new Intl.NumberFormat("en-US", {
    currency: "USD",
    maximumFractionDigits: 0,
    style: "currency"
  }).format(Number(value ?? 0));
}

function formatPercent(value: number | string | undefined) {
  return `${(Number(value ?? 0) * 100).toFixed(2)}%`;
}

function metricValue(row: Record<string, string>, key: string) {
  return row[key] ?? "0";
}

function auditValue(row: Record<string, string | number>, key: string) {
  return row[key] ?? 0;
}

export default function SiteAuditPage() {
  const [report, setReport] = useState<SiteAuditReport | null>(null);
  const [days, setDays] = useState(30);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadAudit(selectedDays = days) {
    setIsLoading(true);
    setError("");
    try {
      const data = await fetchSiteAudit(selectedDays);
      setReport(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load GA4 site audit.");
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    loadAudit(30);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const kpis = useMemo(() => {
    if (!report) {
      return [];
    }
    return [
      { label: "Sessions", value: formatNumber(report.kpis.sessions) },
      { label: "Active users", value: formatNumber(report.kpis.active_users) },
      { label: "Total users", value: formatNumber(report.kpis.total_users) },
      { label: "Pageviews", value: formatNumber(report.kpis.pageviews) },
      { label: "Engagement rate", value: formatPercent(report.kpis.engagement_rate) },
      { label: "Avg engagement", value: report.kpis.average_engagement_duration },
      { label: "Events", value: formatNumber(report.kpis.event_count) },
      { label: "Conversions", value: formatNumber(report.kpis.conversions) },
      { label: "Revenue", value: formatCurrency(report.kpis.total_revenue) },
      { label: "Conversion rate", value: formatPercent(report.kpis.conversion_rate) }
    ];
  }, [report]);

  function handleDaysChange(value: number) {
    setDays(value);
    loadAudit(value);
  }

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <p className="eyebrow">GA4 Site Intelligence</p>
          <h1>Site Audit Dashboard</h1>
          <p>Audit complet du site connecté avec les KPI Analytics et Search Console.</p>
        </div>
        <select className="period-select" value={days} onChange={(event) => handleDaysChange(Number(event.target.value))}>
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
        </select>
      </div>

      {error ? <div className="alert">{error}</div> : null}

      {isLoading ? (
        <section className="loading-card">Loading GA4 site audit...</section>
      ) : report ? (
        <div className="audit-page">
          <section className="audit-hero">
            <div>
              <p className="eyebrow">Connected website</p>
              <h2>{report.website.name}</h2>
              <p>{report.website.domain_url ?? "No domain URL saved"}</p>
            </div>
            <div className="audit-hero__meta">
              <span>{report.website.is_full_audit_ready ? "Analytics + Search Console connected" : "Analytics connected only"}</span>
              <strong>
                {report.period.start_date} to {report.period.end_date}
              </strong>
            </div>
          </section>

          <section className="audit-source-section">
            <div className="section-heading source-heading">
              <div>
                <p className="eyebrow">Analytics</p>
                <h2>GA4 Website Performance</h2>
              </div>
              <span>{report.website.ga4_property_id}</span>
            </div>
            <div className="audit-kpi-grid">
              {kpis.map((kpi) => (
                <article className="audit-kpi" key={kpi.label}>
                  <span>{kpi.label}</span>
                  <strong>{kpi.value}</strong>
                </article>
              ))}
            </div>
          </section>

          <div className="audit-grid">
            <section className="audit-panel audit-panel--wide">
              <div className="section-heading">
                <h2>Traffic by Channel</h2>
                <span>{report.traffic_by_channel.length} channels</span>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Channel</th>
                      <th>Sessions</th>
                      <th>Active users</th>
                      <th>Engagement rate</th>
                      <th>Avg engagement</th>
                      <th>Revenue</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.traffic_by_channel.map((row) => (
                      <tr key={row.sessionDefaultChannelGroup}>
                        <td>{row.sessionDefaultChannelGroup || "Unassigned"}</td>
                        <td>{formatNumber(metricValue(row, "sessions"))}</td>
                        <td>{formatNumber(metricValue(row, "activeUsers"))}</td>
                        <td>{formatPercent(metricValue(row, "engagementRate"))}</td>
                        <td>{Math.round(Number(metricValue(row, "averageSessionDuration")))}s</td>
                        <td>{formatCurrency(metricValue(row, "totalRevenue"))}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="audit-panel">
              <div className="section-heading">
                <h2>Sessions / Channel</h2>
              </div>
              <div className="bar-list">
                {report.sessions_by_channel.map((item) => {
                  const max = Math.max(...report.sessions_by_channel.map((channel) => channel.sessions), 1);
                  return (
                    <div className="bar-row" key={item.channel}>
                      <div>
                        <span>{item.channel}</span>
                        <strong>{formatNumber(item.sessions)}</strong>
                      </div>
                      <i style={{ width: `${Math.max((item.sessions / max) * 100, 4)}%` }} />
                    </div>
                  );
                })}
              </div>
            </section>

            <section className="audit-panel">
              <div className="section-heading">
                <h2>Countries</h2>
                <span>Top 20</span>
              </div>
              <div className="compact-list">
                {report.countries.map((row) => (
                  <div key={row.country}>
                    <strong>{row.country || "Unknown"}</strong>
                    <span>
                      {formatNumber(metricValue(row, "sessions"))} sessions · {formatNumber(metricValue(row, "activeUsers"))} users ·{" "}
                      {formatPercent(metricValue(row, "engagementRate"))}
                    </span>
                  </div>
                ))}
              </div>
            </section>

            <section className="audit-panel">
              <div className="section-heading">
                <h2>Top Click Events</h2>
                <span>Top 5</span>
              </div>
              <div className="compact-list">
                {report.top_click_events.map((row) => (
                  <div key={row.eventName}>
                    <strong>{row.eventName}</strong>
                    <span>
                      {formatNumber(metricValue(row, "eventCount"))} events · {formatNumber(metricValue(row, "activeUsers"))} users
                    </span>
                  </div>
                ))}
              </div>
            </section>

            <section className="audit-panel audit-panel--wide">
              <div className="section-heading">
                <h2>Top URLs by Traffic</h2>
                <span>Top 20</span>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>URL</th>
                      <th>Title</th>
                      <th>Sessions</th>
                      <th>Views</th>
                      <th>Active users</th>
                      <th>Engagement</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.top_urls.map((row) => (
                      <tr key={`${row.pagePathPlusQueryString}-${row.pageTitle}`}>
                        <td className="url-cell">{row.pagePathPlusQueryString}</td>
                        <td>{row.pageTitle || "—"}</td>
                        <td>{formatNumber(metricValue(row, "sessions"))}</td>
                        <td>{formatNumber(metricValue(row, "screenPageViews"))}</td>
                        <td>{formatNumber(metricValue(row, "activeUsers"))}</td>
                        <td>{formatPercent(metricValue(row, "engagementRate"))}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </div>

          <section className="audit-source-section">
            <div className="section-heading source-heading">
              <div>
                <p className="eyebrow">Search Console</p>
                <h2>Organic Search Audit</h2>
              </div>
              <span>{report.website.search_console_site_url ?? "Not connected"}</span>
            </div>
            {report.search_console ? (
              <>
                <div className="audit-kpi-grid">
                  <article className="audit-kpi">
                    <span>Clicks</span>
                    <strong>{formatNumber(report.search_console.summary.clicks)}</strong>
                  </article>
                  <article className="audit-kpi">
                    <span>Impressions</span>
                    <strong>{formatNumber(report.search_console.summary.impressions)}</strong>
                  </article>
                  <article className="audit-kpi">
                    <span>CTR</span>
                    <strong>{formatPercent(report.search_console.summary.ctr)}</strong>
                  </article>
                  <article className="audit-kpi">
                    <span>Average position</span>
                    <strong>{report.search_console.summary.average_position.toFixed(1)}</strong>
                  </article>
                </div>

                <div className="audit-grid">
                  <section className="audit-panel audit-panel--wide">
                    <div className="section-heading">
                      <h2>Top Search Queries</h2>
                      <span>Top 20</span>
                    </div>
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Query</th>
                            <th>Clicks</th>
                            <th>Impressions</th>
                            <th>CTR</th>
                            <th>Position</th>
                          </tr>
                        </thead>
                        <tbody>
                          {report.search_console.top_queries.map((row) => (
                            <tr key={String(row.query)}>
                              <td>{String(row.query || "Unknown query")}</td>
                              <td>{formatNumber(auditValue(row, "clicks"))}</td>
                              <td>{formatNumber(auditValue(row, "impressions"))}</td>
                              <td>{formatPercent(auditValue(row, "ctr"))}</td>
                              <td>{Number(auditValue(row, "position")).toFixed(1)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>

                  <section className="audit-panel audit-panel--wide">
                    <div className="section-heading">
                      <h2>Top Organic Pages</h2>
                      <span>Top 20</span>
                    </div>
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Page</th>
                            <th>Clicks</th>
                            <th>Impressions</th>
                            <th>CTR</th>
                            <th>Position</th>
                          </tr>
                        </thead>
                        <tbody>
                          {report.search_console.top_pages.map((row) => (
                            <tr key={String(row.page)}>
                              <td className="url-cell">{String(row.page || "Unknown page")}</td>
                              <td>{formatNumber(auditValue(row, "clicks"))}</td>
                              <td>{formatNumber(auditValue(row, "impressions"))}</td>
                              <td>{formatPercent(auditValue(row, "ctr"))}</td>
                              <td>{Number(auditValue(row, "position")).toFixed(1)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </section>

                  <section className="audit-panel">
                    <div className="section-heading">
                      <h2>Countries</h2>
                      <span>Search</span>
                    </div>
                    <div className="compact-list">
                      {report.search_console.countries.map((row) => (
                        <div key={String(row.country)}>
                          <strong>{String(row.country || "Unknown")}</strong>
                          <span>
                            {formatNumber(auditValue(row, "clicks"))} clicks · {formatNumber(auditValue(row, "impressions"))} impressions
                          </span>
                        </div>
                      ))}
                    </div>
                  </section>

                  <section className="audit-panel">
                    <div className="section-heading">
                      <h2>Devices</h2>
                      <span>Search</span>
                    </div>
                    <div className="compact-list">
                      {report.search_console.devices.map((row) => (
                        <div key={String(row.device)}>
                          <strong>{String(row.device || "Unknown")}</strong>
                          <span>
                            {formatNumber(auditValue(row, "clicks"))} clicks · {formatPercent(auditValue(row, "ctr"))} CTR
                          </span>
                        </div>
                      ))}
                    </div>
                  </section>
                </div>
              </>
            ) : (
              <div className="empty-state">Connect Search Console to this location to launch a full two-platform audit.</div>
            )}
          </section>

          <section className="audit-source-section">
            <div className="section-heading source-heading">
              <div>
                <p className="eyebrow">Google Ads</p>
                <h2>Paid Acquisition Audit</h2>
              </div>
              <span>{report.website.google_ads_customer_id ?? "Not connected"}</span>
            </div>
            {report.google_ads ? (
              <>
                <div className="audit-kpi-grid">
                  <article className="audit-kpi">
                    <span>Spend</span>
                    <strong>{formatCurrency(report.google_ads.summary.spend)}</strong>
                  </article>
                  <article className="audit-kpi">
                    <span>Clicks</span>
                    <strong>{formatNumber(report.google_ads.summary.clicks)}</strong>
                  </article>
                  <article className="audit-kpi">
                    <span>Conversions</span>
                    <strong>{formatNumber(report.google_ads.summary.conversions)}</strong>
                  </article>
                  <article className="audit-kpi">
                    <span>ROAS</span>
                    <strong>{report.google_ads.summary.roas.toFixed(2)}x</strong>
                  </article>
                </div>

                <div className="audit-grid">
                  <section className="audit-panel audit-panel--wide">
                    <div className="section-heading">
                      <h2>Top Paid Campaigns</h2>
                      <span>By spend</span>
                    </div>
                    <div className="table-wrap">
                      <table>
                        <thead>
                          <tr>
                            <th>Campaign</th>
                            <th>Spend</th>
                            <th>Clicks</th>
                            <th>CTR</th>
                            <th>Conversions</th>
                            <th>CPA</th>
                            <th>ROAS</th>
                          </tr>
                        </thead>
                        <tbody>
                          {report.google_ads.top_campaigns.map((row) => (
                            <tr key={String(row.campaign_name)}>
                              <td>{String(row.campaign_name || "Unassigned campaign")}</td>
                              <td>{formatCurrency(auditValue(row, "spend"))}</td>
                              <td>{formatNumber(auditValue(row, "clicks"))}</td>
                              <td>{formatPercent(auditValue(row, "ctr"))}</td>
                              <td>{formatNumber(auditValue(row, "conversions"))}</td>
                              <td>{formatCurrency(auditValue(row, "cpa"))}</td>
                              <td>{Number(auditValue(row, "roas")).toFixed(2)}x</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {report.google_ads.top_campaigns.length === 0 ? (
                      <div className="empty-state">Google Ads is connected, but no campaign metrics were found for this period.</div>
                    ) : null}
                  </section>
                </div>
              </>
            ) : (
              <div className="empty-state">Connect Google Ads to this location to add spend, CPA and ROAS diagnostics to the audit.</div>
            )}
          </section>
        </div>
      ) : null}
    </AppShell>
  );
}

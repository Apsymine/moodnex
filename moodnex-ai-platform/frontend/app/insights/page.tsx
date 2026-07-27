"use client";

import { useEffect, useState } from "react";
import AppShell from "@/components/AppShell";
import StatusBadge from "@/components/StatusBadge";
import {
  Insight,
  InsightStatus,
  StrategicAnalysis,
  fetchInsights,
  fetchStrategicAnalysis,
  generateGoogleSearchInsights,
  updateInsightStatus
} from "@/lib/api";

const statuses: InsightStatus[] = ["open", "in_progress", "resolved", "dismissed"];

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short"
  }).format(new Date(value));
}

function formatStatusLabel(status: InsightStatus) {
  return status.replace("_", " ");
}

function displayValue(value: unknown) {
  if (value === null || value === undefined || value === "") {
    return "—";
  }
  if (Array.isArray(value)) {
    return value.join(", ");
  }
  return String(value);
}

function formatPercentDecimal(value: unknown) {
  const numberValue = Number(value);
  if (Number.isNaN(numberValue)) {
    return displayValue(value);
  }
  return `${(numberValue * 100).toFixed(2)}%`;
}

function formatMoney(value: unknown) {
  const numberValue = Number(value);
  if (Number.isNaN(numberValue)) {
    return displayValue(value);
  }
  return new Intl.NumberFormat("en-US", {
    currency: "USD",
    maximumFractionDigits: 0,
    style: "currency"
  }).format(numberValue);
}

function humanizeKey(value: string) {
  return value.replace(/_/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function isSearchConsoleTopic(value: unknown) {
  const text = String(value ?? "").toLowerCase();
  return [
    "search console",
    "seo",
    "organic",
    "query",
    "queries",
    "impression",
    "ctr",
    "position",
    "index",
    "page"
  ].some((keyword) => text.includes(keyword));
}

function isGoogleAdsTopic(value: unknown) {
  const text = String(value ?? "").toLowerCase();
  return [
    "google ads",
    "paid",
    "campaign",
    "campaigns",
    "spend",
    "budget",
    "retargeting"
  ].some((keyword) => text.includes(keyword));
}

function isSocialTopic(value: unknown) {
  const text = String(value ?? "").toLowerCase();
  return ["social", "facebook", "instagram", "threads", "linkedin", "twitter", "x.com"].some((keyword) => text.includes(keyword));
}

function isDirectTopic(value: unknown) {
  const text = String(value ?? "").toLowerCase();
  return ["direct", "newsletter", "push", "utm"].some((keyword) => text.includes(keyword));
}

function isTechnicalSeoTopic(value: unknown) {
  const text = String(value ?? "").toLowerCase();
  return ["technical_seo", "hreflang", "canonical", "h1", "robots", "backlinks", "maillage", "meta description"].some((keyword) =>
    text.includes(keyword)
  );
}

function isSearchConsoleInsight(insight: Insight) {
  return [insight.title, insight.description, insight.recommendation, insight.category, insight.generated_by].some(isSearchConsoleTopic);
}

function isGoogleAdsInsight(insight: Insight) {
  const category = String(insight.category ?? "").toLowerCase();
  const generatedBy = String(insight.generated_by ?? "").toLowerCase();
  return (
    category.includes("google_ads") ||
    category.includes("paid_media") ||
    generatedBy.includes("google_ads") ||
    [insight.title, insight.description, insight.recommendation].some(isGoogleAdsTopic)
  );
}

function isSearchConsoleRecommendation(recommendation: Record<string, unknown>) {
  return [recommendation.area, recommendation.recommendation, recommendation.why_it_matters].some(isSearchConsoleTopic);
}

function isGoogleAdsRecommendation(recommendation: Record<string, unknown>) {
  return [recommendation.area, recommendation.recommendation, recommendation.why_it_matters].some(isGoogleAdsTopic);
}

function insightSource(insight: Insight) {
  if (isGoogleAdsInsight(insight)) {
    return "ads";
  }
  if (isSearchConsoleInsight(insight) || isTechnicalSeoTopic(insight.category) || isTechnicalSeoTopic(insight.generated_by)) {
    return "search";
  }
  if ([insight.title, insight.description, insight.recommendation, insight.category, insight.generated_by].some(isSocialTopic)) {
    return "social";
  }
  if ([insight.title, insight.description, insight.recommendation, insight.category, insight.generated_by].some(isDirectTopic)) {
    return "direct";
  }
  return "analytics";
}

function sourceLabel(source: string) {
  if (source === "ads") return "Google Ads";
  if (source === "search") return "Search Console";
  if (source === "social") return "Social";
  if (source === "direct") return "Direct";
  return "Analytics";
}

function keyValueEntries(record: Record<string, unknown>) {
  return Object.entries(record).filter(([, value]) => value !== null && value !== undefined && value !== "");
}

function InsightQueueCard({
  insight,
  onStatusChange,
  updatingId
}: {
  insight: Insight;
  onStatusChange: (insightId: string, status: InsightStatus) => void;
  updatingId: string | null;
}) {
  const source = insightSource(insight);
  return (
    <article className="premium-insight-card">
      <div className="premium-insight-card__top">
        <div>
          <span className={`source-chip source-chip--${source}`}>
            {sourceLabel(source)}
          </span>
          <h3>{insight.title}</h3>
        </div>
        <StatusBadge status={insight.status} />
      </div>
      <p>{insight.description}</p>
      {insight.recommendation ? <p className="recommendation">{insight.recommendation}</p> : null}
      <div className="premium-insight-card__meta">
        <span>{insight.priority}</span>
        <span>{insight.category ?? "General"}</span>
        <span>{formatDate(insight.created_at)}</span>
      </div>
      <label className="status-control">
        Status
        <select
          disabled={updatingId === insight.id}
          onChange={(event) => onStatusChange(insight.id, event.target.value as InsightStatus)}
          value={insight.status}
        >
          {statuses.map((status) => (
            <option key={status} value={status}>
              {formatStatusLabel(status)}
            </option>
          ))}
        </select>
      </label>
    </article>
  );
}

function StrategicCard({
  title,
  items,
  tone = "analytics"
}: {
  title: string;
  items: Array<[string, unknown]>;
  tone?: "analytics" | "search" | "ads";
}) {
  return (
    <article className={`strategic-card strategic-card--${tone}`}>
      <div className="strategic-card__heading">
        <span className={`source-chip source-chip--${tone}`}>
          {tone === "ads" ? "Google Ads" : tone === "search" ? "Search Console" : "Analytics"}
        </span>
        <h3>{title}</h3>
      </div>
      <div className="strategic-card__items">
        {items.map(([label, value]) => (
          <div key={label}>
            <span>{humanizeKey(label)}</span>
            <strong>{Array.isArray(value) ? value.join(", ") : displayValue(value)}</strong>
          </div>
        ))}
      </div>
    </article>
  );
}

export default function InsightsPage() {
  const [insights, setInsights] = useState<Insight[]>([]);
  const [analysis, setAnalysis] = useState<StrategicAnalysis | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    Promise.all([fetchStrategicAnalysis(), fetchInsights()])
      .then(([analysisData, insightsData]) => {
        setAnalysis(analysisData);
        setInsights(insightsData);
      })
      .catch(() => setError("Unable to load insights."))
      .finally(() => setIsLoading(false));
  }, []);

  async function handleStatusChange(insightId: string, status: InsightStatus) {
    setUpdatingId(insightId);
    setError("");

    try {
      const updated = await updateInsightStatus(insightId, status);
      setInsights((current) => current.map((insight) => (insight.id === insightId ? updated : insight)));
    } catch {
      setError("Unable to update insight status.");
    } finally {
      setUpdatingId(null);
    }
  }

  async function handleGenerateInsights() {
    setIsGenerating(true);
    setError("");
    setSuccess("");

    try {
      const response = await generateGoogleSearchInsights();
      const [analysisData, insightsData] = await Promise.all([fetchStrategicAnalysis(), fetchInsights()]);
      setAnalysis(analysisData);
      setInsights(insightsData);
      setSuccess(`${response.generated_count} GA4 + Search Console operational insights generated.`);
    } catch {
      setError("Unable to generate GA4 + Search Console insights. Check that Google Analytics and Search Console are connected.");
    } finally {
      setIsGenerating(false);
    }
  }

  const overview = analysis?.latest_connected_website_overview ?? {};
  const kpiOverview: Array<[string, unknown]> = [
    ["Sessions", overview.total_sessions],
    ["Users", overview.total_users],
    ["Conversions", overview.total_conversions],
    ["Revenue", formatMoney(overview.total_revenue)],
    ["Spend", formatMoney(overview.total_spend)],
    ["CPA", formatMoney(overview.average_cpa)],
    ["ROAS", `${Number(overview.average_roas ?? 0).toFixed(2)}x`],
    ["Conversion rate", formatPercentDecimal(overview.average_conversion_rate)]
  ];
  const googleAdsInsights = insights.filter(isGoogleAdsInsight);
  const analyticsInsights = insights.filter((insight) => !isSearchConsoleInsight(insight) && !isGoogleAdsInsight(insight));
  const searchConsoleInsights = insights.filter(isSearchConsoleInsight);
  const analyticsRecommendations = (analysis?.recommendations ?? []).filter(
    (recommendation) => !isSearchConsoleRecommendation(recommendation) && !isGoogleAdsRecommendation(recommendation)
  );
  const searchConsoleRecommendations = (analysis?.recommendations ?? []).filter(isSearchConsoleRecommendation);
  const googleAdsRecommendations = (analysis?.recommendations ?? []).filter(isGoogleAdsRecommendation);

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <p className="eyebrow">AI recommendations</p>
          <h1>Insights</h1>
          <p>Prioritized GA4 and Search Console opportunities ready for channel optimization.</p>
        </div>
        <button className="primary-button" disabled={isGenerating} type="button" onClick={handleGenerateInsights}>
          {isGenerating ? "Generating..." : "Generate GA4 + Search Console Insights"}
        </button>
      </div>

      {error ? <div className="alert">{error}</div> : null}
      {success ? <div className="success-alert">{success}</div> : null}

      {isLoading ? (
        <section className="loading-card">Loading strategic analysis...</section>
      ) : analysis ? (
        <section className="intelligence-overview">
          <div className="overview-hero">
            <div>
              <p className="eyebrow">Latest connected website</p>
              <h2>{displayValue(overview.website_name)}</h2>
              <p>{displayValue(overview.domain_url)}</p>
            </div>
            <div className="overview-meta">
              <span>{displayValue(overview.connected_platforms)}</span>
              <strong>Last sync: {displayValue(overview.last_sync_date)}</strong>
            </div>
          </div>

          <div className="overview-kpi-grid">
            {kpiOverview.map(([label, value]) => (
              <article className="overview-kpi" key={label}>
                <span>{label}</span>
                <strong>{displayValue(value)}</strong>
              </article>
            ))}
          </div>

          <div className="overview-signal-grid">
            <article>
              <span>Traffic trend</span>
              <strong>{displayValue(overview.traffic_trend)}</strong>
            </article>
            <article>
              <span>Best acquisition channel</span>
              <strong>{displayValue(overview.best_acquisition_channel)}</strong>
            </article>
            <article>
              <span>Best performing location</span>
              <strong>{displayValue(overview.best_performing_location)}</strong>
            </article>
            <article>
              <span>Worst performing location</span>
              <strong>{displayValue(overview.worst_performing_location)}</strong>
            </article>
          </div>
        </section>
      ) : null}

      {analysis ? (
        <section className="premium-analysis">
          <div className="section-heading source-heading">
            <div>
              <p className="eyebrow">Strategic insight layer</p>
              <h2>Executive Intelligence</h2>
            </div>
            <span>{analysis.recommendations.length} recommendations</span>
          </div>

          <div className="strategic-card-grid">
            <StrategicCard title="Executive Summary" items={keyValueEntries(analysis.executive_summary).slice(0, 6)} />
            <StrategicCard title="Traffic & Acquisition" items={keyValueEntries(analysis.traffic_analysis).slice(0, 5)} />
            <StrategicCard title="Conversion Intelligence" items={keyValueEntries(analysis.conversion_analysis).slice(0, 5)} />
            <StrategicCard title="Revenue & ROAS" items={keyValueEntries(analysis.revenue_analysis).slice(0, 5)} />
            <StrategicCard title="Predictive Outlook" items={keyValueEntries(analysis.predictive_insights).slice(0, 4)} />
            <StrategicCard
              title="Google Ads Efficiency"
              tone="ads"
              items={[
                ["connected_platform", isGoogleAdsTopic(overview.connected_platforms) ? "Google Ads connected" : "Connect Google Ads to unlock spend-level insights"],
                ["paid_recommendations", googleAdsRecommendations.length],
                ["primary_focus", googleAdsRecommendations[0]?.recommendation ?? "Campaign, budget, CPA and ROAS intelligence pending"],
                ["why_it_matters", googleAdsRecommendations[0]?.why_it_matters ?? "Google Ads connects media spend to conversion quality and revenue efficiency."]
              ]}
            />
            <StrategicCard
              title="Search Visibility"
              tone="search"
              items={[
                ["connected_platform", isSearchConsoleTopic(overview.connected_platforms) ? "Google Search Console connected" : "Connect Search Console to unlock query-level insights"],
                ["seo_recommendations", searchConsoleRecommendations.length],
                ["primary_focus", searchConsoleRecommendations[0]?.recommendation ?? "Organic query and landing-page intelligence pending"],
                ["why_it_matters", searchConsoleRecommendations[0]?.why_it_matters ?? "Search Console adds impression, CTR and position context on top of GA4 behavior."]
              ]}
            />
          </div>

          <div className="split-insight-layout">
            <section className="data-section">
              <div className="section-heading">
                <h2>Analytics Recommendations</h2>
                <span>{analyticsRecommendations.length}</span>
              </div>
              <div className="recommendation-grid">
                {analyticsRecommendations.map((recommendation, index) => (
                  <article className="recommendation-card" key={`${recommendation.area}-${index}`}>
                    <span>{displayValue(recommendation.priority)} · {displayValue(recommendation.area)}</span>
                    <strong>{displayValue(recommendation.recommendation)}</strong>
                    <p>{displayValue(recommendation.why_it_matters)}</p>
                  </article>
                ))}
              </div>
            </section>

            <section className="data-section">
              <div className="section-heading">
                <h2>Google Ads Recommendations</h2>
                <span>{googleAdsRecommendations.length}</span>
              </div>
              <div className="recommendation-grid">
                {googleAdsRecommendations.map((recommendation, index) => (
                  <article className="recommendation-card recommendation-card--ads" key={`${recommendation.area}-${index}`}>
                    <span>{displayValue(recommendation.priority)} · {displayValue(recommendation.area)}</span>
                    <strong>{displayValue(recommendation.recommendation)}</strong>
                    <p>{displayValue(recommendation.why_it_matters)}</p>
                  </article>
                ))}
                {googleAdsRecommendations.length === 0 ? (
                  <p className="empty-state">Connect Google Ads to generate CPA, ROAS and budget recommendations.</p>
                ) : null}
              </div>
            </section>

            <section className="data-section">
              <div className="section-heading">
                <h2>Search Console Recommendations</h2>
                <span>{searchConsoleRecommendations.length}</span>
              </div>
              <div className="recommendation-grid">
                {searchConsoleRecommendations.map((recommendation, index) => (
                  <article className="recommendation-card recommendation-card--search" key={`${recommendation.area}-${index}`}>
                    <span>{displayValue(recommendation.priority)} · {displayValue(recommendation.area)}</span>
                    <strong>{displayValue(recommendation.recommendation)}</strong>
                    <p>{displayValue(recommendation.why_it_matters)}</p>
                  </article>
                ))}
                {searchConsoleRecommendations.length === 0 ? (
                  <p className="empty-state">Connect Search Console to generate query, CTR and landing-page recommendations.</p>
                ) : null}
              </div>
            </section>
          </div>
        </section>
      ) : null}

      <section className="premium-insight-queue">
        <div className="section-heading source-heading">
          <div>
            <p className="eyebrow">Operational queue</p>
            <h2>Insight Queue</h2>
          </div>
          <span>{insights.length} insights</span>
        </div>
        {isLoading ? (
          <div className="loading-card">Loading insights...</div>
        ) : (
          <div className="split-insight-layout">
            <section className="insight-source-column">
              <div className="insight-source-column__heading">
                <span className="source-chip source-chip--analytics">Analytics</span>
                <strong>{analyticsInsights.length} insights</strong>
              </div>
              <div className="premium-insight-list">
                {analyticsInsights.map((insight) => (
                  <InsightQueueCard
                    insight={insight}
                    key={insight.id}
                    onStatusChange={handleStatusChange}
                    updatingId={updatingId}
                  />
                ))}
                {analyticsInsights.length === 0 ? <p className="empty-state">No Analytics insights available.</p> : null}
              </div>
            </section>

            <section className="insight-source-column">
              <div className="insight-source-column__heading">
                <span className="source-chip source-chip--ads">Google Ads</span>
                <strong>{googleAdsInsights.length} insights</strong>
              </div>
              <div className="premium-insight-list">
                {googleAdsInsights.map((insight) => (
                  <InsightQueueCard
                    insight={insight}
                    key={insight.id}
                    onStatusChange={handleStatusChange}
                    updatingId={updatingId}
                  />
                ))}
                {googleAdsInsights.length === 0 ? (
                  <p className="empty-state">No Google Ads insights yet. Connect Google Ads and sync campaign metrics when available.</p>
                ) : null}
              </div>
            </section>

            <section className="insight-source-column">
              <div className="insight-source-column__heading">
                <span className="source-chip source-chip--search">Search Console</span>
                <strong>{searchConsoleInsights.length} insights</strong>
              </div>
              <div className="premium-insight-list">
                {searchConsoleInsights.map((insight) => (
                  <InsightQueueCard
                    insight={insight}
                    key={insight.id}
                    onStatusChange={handleStatusChange}
                    updatingId={updatingId}
                  />
                ))}
                {searchConsoleInsights.length === 0 ? (
                  <p className="empty-state">No Search Console insights yet. Connect Search Console and generate insights after data is available.</p>
                ) : null}
              </div>
            </section>
          </div>
        )}
      </section>
    </AppShell>
  );
}

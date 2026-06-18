"use client";

import { Suspense, useEffect, useMemo, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import AppShell from "@/components/AppShell";
import {
  ApiError,
  Ga4Property,
  Location,
  MetaAccount,
  SearchConsoleSite,
  connectLocationGa4,
  connectLocationGoogleAds,
  connectLocationMeta,
  connectLocationSearchConsole,
  createLocation,
  fetchLocations,
  getGoogleAuthUrl,
  getMetaAuthUrl,
  listGa4Properties,
  listMetaAccounts,
  listSearchConsoleSites,
  syncLocationGa4,
  syncLocationGoogleAds,
  syncLocationMetaSocial
} from "@/lib/api";

type FormState = {
  name: string;
  website: string;
  city: string;
  country: string;
};

const initialForm: FormState = {
  name: "",
  website: "",
  city: "",
  country: ""
};

function ConnectPageContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [locations, setLocations] = useState<Location[]>([]);
  const [selectedLocationId, setSelectedLocationId] = useState("");
  const [properties, setProperties] = useState<Ga4Property[]>([]);
  const [selectedPropertyId, setSelectedPropertyId] = useState("");
  const [searchConsoleSites, setSearchConsoleSites] = useState<SearchConsoleSite[]>([]);
  const [selectedSearchConsoleSite, setSelectedSearchConsoleSite] = useState("");
  const [googleAdsCustomerId, setGoogleAdsCustomerId] = useState("");
  const [metaAccounts, setMetaAccounts] = useState<MetaAccount[]>([]);
  const [selectedMetaAccountId, setSelectedMetaAccountId] = useState("");
  const [manualMetaAccountId, setManualMetaAccountId] = useState("");
  const [form, setForm] = useState<FormState>(initialForm);
  const [isLoading, setIsLoading] = useState(true);
  const [busyAction, setBusyAction] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const selectedLocation = useMemo(
    () => locations.find((location) => location.id === selectedLocationId) ?? null,
    [locations, selectedLocationId]
  );
  const isFullAuditReady = Boolean(selectedLocation?.ga4_property_id && selectedLocation.search_console_site_url);
  const isGoogleAdsReady = Boolean(selectedLocation?.google_ads_customer_id);
  const isMetaReady = Boolean(selectedLocation?.meta_account_id);

  useEffect(() => {
    const googleStatus = searchParams.get("google");
    const message = searchParams.get("message");
    if (googleStatus === "connected") {
      setSuccess("Google is connected. Load GA4 properties, Search Console sites and attach the Google Ads customer next.");
    }
    if (googleStatus === "error") {
      const description = searchParams.get("description");
      setError(`Google OAuth failed${message ? `: ${message}` : ""}${description ? ` - ${description}` : "."}`);
    }
    const metaStatus = searchParams.get("meta");
    if (metaStatus === "connected") {
      setSuccess("Meta is connected. Load Meta accounts and attach the right social account to this location.");
    }
    if (metaStatus === "error") {
      const description = searchParams.get("description");
      setError(`Meta OAuth failed${message ? `: ${message}` : ""}${description ? ` - ${description}` : "."}`);
    }
  }, [searchParams]);

  useEffect(() => {
    fetchLocations()
      .then((data) => {
        setLocations(data);
        const requestedLocationId = searchParams.get("location");
        const defaultLocation = data.find((location) => location.id === requestedLocationId) ?? data[0];
        if (defaultLocation) {
          setSelectedLocationId(defaultLocation.id);
        }
      })
      .catch(() => setError("Unable to load locations."))
      .finally(() => setIsLoading(false));
  }, [searchParams]);

  function updateForm(field: keyof FormState, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function handleCreateLocation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");
    setBusyAction("create");
    try {
      const location = await createLocation({
        name: form.name,
        website: form.website || null,
        city: form.city || null,
        country: form.country || null
      });
      setLocations((current) => [location, ...current]);
      setSelectedLocationId(location.id);
      setForm(initialForm);
      setSuccess("Location created. You can connect it to GA4 and Search Console now.");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to create this location. Check the website URL includes https://."
      );
    } finally {
      setBusyAction("");
    }
  }

  async function handleConnectGoogle() {
    setError("");
    setSuccess("");
    setBusyAction("oauth");
    try {
      const response = await getGoogleAuthUrl();
      window.location.href = response.auth_url;
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to start Google OAuth. Check backend Google credentials.");
      setBusyAction("");
    }
  }

  async function handleConnectMeta() {
    setError("");
    setSuccess("");
    setBusyAction("meta-oauth");
    try {
      const response = await getMetaAuthUrl();
      window.location.href = response.auth_url;
    } catch (err) {
      const message = err instanceof ApiError ? err.message : "";
      setError(
        message.includes("Meta OAuth credentials")
          ? "Configuration Meta manquante: ajoute META_APP_ID et META_APP_SECRET dans backend/.env, puis redemarre le backend."
          : message || "Unable to start Meta OAuth. Check backend Meta credentials."
      );
      setBusyAction("");
    }
  }

  async function handleLoadProperties() {
    setError("");
    setSuccess("");
    setBusyAction("properties");
    try {
      const data = await listGa4Properties();
      setProperties(data);
      setSelectedPropertyId(data[0]?.property_id ?? "");
      setSuccess(data.length ? "GA4 properties loaded." : "No GA4 properties found for this Google account.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load GA4 properties. Connect Google Analytics first.");
    } finally {
      setBusyAction("");
    }
  }

  async function handleLoadSearchConsoleSites() {
    setError("");
    setSuccess("");
    setBusyAction("search-console-sites");
    try {
      const data = await listSearchConsoleSites();
      setSearchConsoleSites(data);
      setSelectedSearchConsoleSite(data[0]?.site_url ?? "");
      setSuccess(data.length ? "Search Console sites loaded." : "No Search Console sites found for this Google account.");
    } catch (err) {
      const message = err instanceof ApiError ? err.message : "";
      const isApiDisabled =
        message.includes("searchconsole.googleapis.com") ||
        message.toLowerCase().includes("search console api has not been used") ||
        message.toLowerCase().includes("disabled");
      setError(
        message
          ? isApiDisabled
            ? `${message} After enabling the API in Google Cloud, wait a few minutes and click “Load Search Console Sites” again.`
            : message
          : "Unable to load Search Console sites. Reconnect Google and approve Search Console access."
      );
    } finally {
      setBusyAction("");
    }
  }

  async function handleAttachProperty() {
    if (!selectedLocationId || !selectedPropertyId) {
      setError("Choose a location and a GA4 property first.");
      return;
    }

    setError("");
    setSuccess("");
    setBusyAction("attach");
    try {
      const updated = await connectLocationGa4(selectedLocationId, selectedPropertyId);
      setLocations((current) => current.map((location) => (location.id === updated.id ? updated : location)));
      setSuccess("GA4 property attached to this location.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to attach this GA4 property.");
    } finally {
      setBusyAction("");
    }
  }

  async function handleAttachSearchConsole() {
    if (!selectedLocationId || !selectedSearchConsoleSite) {
      setError("Choose a location and a Search Console site first.");
      return;
    }

    setError("");
    setSuccess("");
    setBusyAction("attach-search-console");
    try {
      const updated = await connectLocationSearchConsole(selectedLocationId, selectedSearchConsoleSite);
      setLocations((current) => current.map((location) => (location.id === updated.id ? updated : location)));
      setSuccess("Search Console site attached to this location.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to attach this Search Console site.");
    } finally {
      setBusyAction("");
    }
  }

  async function handleAttachGoogleAds() {
    if (!selectedLocationId || !googleAdsCustomerId.trim()) {
      setError("Choose a location and enter a Google Ads Customer ID first.");
      return;
    }

    setError("");
    setSuccess("");
    setBusyAction("attach-google-ads");
    try {
      const updated = await connectLocationGoogleAds(selectedLocationId, googleAdsCustomerId);
      setLocations((current) => current.map((location) => (location.id === updated.id ? updated : location)));
      setGoogleAdsCustomerId("");
      setSuccess("Google Ads customer attached to this location.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to attach this Google Ads customer.");
    } finally {
      setBusyAction("");
    }
  }

  async function handleLoadMetaAccounts() {
    setError("");
    setSuccess("");
    setBusyAction("meta-accounts");
    try {
      const data = await listMetaAccounts();
      setMetaAccounts(data);
      setSelectedMetaAccountId(data[0]?.account_id ?? "");
      setSuccess(data.length ? "Meta accounts loaded." : "No Meta pages/accounts found for this Meta login.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to load Meta accounts. Connect Meta first.");
    } finally {
      setBusyAction("");
    }
  }

  async function handleAttachMetaAccount() {
    const accountId = selectedMetaAccountId || manualMetaAccountId.trim();
    if (!selectedLocationId || !accountId) {
      setError("Choose a location and a Meta account first.");
      return;
    }

    setError("");
    setSuccess("");
    setBusyAction("attach-meta");
    try {
      const updated = await connectLocationMeta(selectedLocationId, accountId);
      setLocations((current) => current.map((location) => (location.id === updated.id ? updated : location)));
      setManualMetaAccountId("");
      setSuccess("Meta social account attached to this location.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to attach this Meta account.");
    } finally {
      setBusyAction("");
    }
  }

  async function handleSyncGoogleAds() {
    if (!selectedLocationId || !selectedLocation?.google_ads_customer_id) {
      setError("Attach a Google Ads Customer ID to this location first.");
      return;
    }

    setError("");
    setSuccess("");
    setBusyAction("sync-google-ads");
    try {
      const response = await syncLocationGoogleAds(selectedLocationId, 30);
      setSuccess(`${response.rows_imported} Google Ads campaign rows synced. Open the audit to review paid acquisition data.`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to sync Google Ads data. Check the developer token, OAuth scopes and account access."
      );
    } finally {
      setBusyAction("");
    }
  }

  async function handleSyncMetaSocial() {
    if (!selectedLocationId || !selectedLocation?.meta_account_id) {
      setError("Attach a Meta account to this location first.");
      return;
    }

    setError("");
    setSuccess("");
    setBusyAction("sync-meta-social");
    try {
      const response = await syncLocationMetaSocial(selectedLocationId, 30);
      setSuccess(`${response.rows_imported} Meta social analytics rows synced for Facebook, Instagram and Threads reporting.`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to sync Meta analytics. Check Meta permissions and account access."
      );
    } finally {
      setBusyAction("");
    }
  }

  async function handleSync() {
    if (!selectedLocationId) {
      setError("Choose a location first.");
      return;
    }

    setError("");
    setSuccess("");
    setBusyAction("sync");
    try {
      const response = await syncLocationGa4(selectedLocationId, 30);
      setSuccess(`${response.days_imported} days synced. Redirecting to dashboard...`);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sync GA4 data for this location.");
    } finally {
      setBusyAction("");
    }
  }

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <p className="eyebrow">Integrations</p>
          <h1>Google Integration</h1>
          <p>Create a location, connect Google data sources, then add Meta social analytics in a dedicated section.</p>
        </div>
      </div>

      {error ? <div className="alert">{error}</div> : null}
      {success ? <div className="success-alert">{success}</div> : null}

      <div className="connect-layout">
        <section className="data-section">
          <div className="section-heading">
            <h2>Add Website / Location</h2>
            <span>{locations.length} saved</span>
          </div>
          <form className="connect-form" onSubmit={handleCreateLocation}>
            <label>
              Name
              <input required value={form.name} onChange={(event) => updateForm("name", event.target.value)} />
            </label>
            <label>
              Website URL
              <input
                placeholder="https://example.com"
                type="url"
                value={form.website}
                onChange={(event) => updateForm("website", event.target.value)}
              />
            </label>
            <div className="form-grid">
              <label>
                City
                <input value={form.city} onChange={(event) => updateForm("city", event.target.value)} />
              </label>
              <label>
                Country
                <input value={form.country} onChange={(event) => updateForm("country", event.target.value)} />
              </label>
            </div>
            <button className="primary-button" disabled={busyAction === "create"} type="submit">
              {busyAction === "create" ? "Creating..." : "Add Location"}
            </button>
          </form>
        </section>

        <section className="data-section">
          <div className="section-heading">
            <h2>Google Integration</h2>
            <span>{isFullAuditReady ? "Audit ready" : "Setup required"}</span>
          </div>
          <div className="connect-form">
            <label>
              Location
              <select
                disabled={isLoading || locations.length === 0}
                value={selectedLocationId}
                onChange={(event) => setSelectedLocationId(event.target.value)}
              >
                {locations.map((location) => (
                  <option key={location.id} value={location.id}>
                    {location.name}
                  </option>
                ))}
              </select>
            </label>

            <button className="primary-button" disabled={busyAction === "oauth"} type="button" onClick={handleConnectGoogle}>
              {busyAction === "oauth" ? "Opening Google..." : "Connect Google Analytics + Search Console + Ads"}
            </button>
            <div className="connection-status-grid">
              <span className={`active-pill${selectedLocation?.ga4_property_id ? "" : " active-pill--off"}`}>
                Analytics {selectedLocation?.ga4_property_id ? "connected" : "not connected"}
              </span>
              <span className={`active-pill${selectedLocation?.search_console_site_url ? "" : " active-pill--off"}`}>
                Search Console {selectedLocation?.search_console_site_url ? "connected" : "not connected"}
              </span>
              <span className={`active-pill${isGoogleAdsReady ? "" : " active-pill--off"}`}>
                Google Ads {isGoogleAdsReady ? "connected" : "not connected"}
              </span>
            </div>

            <div className="integration-block">
              <div className="section-heading section-heading--compact">
                <h3>Analytics</h3>
                <span>{selectedLocation?.ga4_property_id ? "Property attached" : "Not attached"}</span>
              </div>
            <button
              className="secondary-button"
              disabled={busyAction === "properties"}
              type="button"
              onClick={handleLoadProperties}
            >
              {busyAction === "properties" ? "Loading..." : "Load GA4 Properties"}
            </button>

            <label>
              GA4 Property
              <select value={selectedPropertyId} onChange={(event) => setSelectedPropertyId(event.target.value)}>
                <option value="">Choose a GA4 property</option>
                {properties.map((property) => (
                  <option key={property.property_id} value={property.property_id}>
                    {property.property_name} - {property.account_name}
                  </option>
                ))}
              </select>
            </label>

            <div className="button-row">
              <button
                className="secondary-button"
                disabled={busyAction === "attach" || !selectedPropertyId}
                type="button"
                onClick={handleAttachProperty}
              >
                {busyAction === "attach" ? "Attaching..." : "Attach Property"}
              </button>
              <button
                className="primary-button"
                disabled={busyAction === "sync" || !selectedLocation?.ga4_property_id}
                type="button"
                onClick={handleSync}
              >
                {busyAction === "sync" ? "Syncing..." : "Sync Last 30 Days"}
              </button>
            </div>

            {selectedLocation?.ga4_property_id ? (
              <p className="helper-text">Connected property: {selectedLocation.ga4_property_id}</p>
            ) : null}
            </div>

            <div className="integration-block">
              <div className="section-heading section-heading--compact">
                <h3>Search Console</h3>
                <span>{selectedLocation?.search_console_site_url ? "Site attached" : "Not attached"}</span>
              </div>
              <button
                className="secondary-button"
                disabled={busyAction === "search-console-sites"}
                type="button"
                onClick={handleLoadSearchConsoleSites}
              >
                {busyAction === "search-console-sites" ? "Loading..." : "Load Search Console Sites"}
              </button>

              <label>
                Search Console Site
                <select value={selectedSearchConsoleSite} onChange={(event) => setSelectedSearchConsoleSite(event.target.value)}>
                  <option value="">Choose a Search Console site</option>
                  {searchConsoleSites.map((site) => (
                    <option key={site.site_url} value={site.site_url}>
                      {site.site_url} - {site.permission_level}
                    </option>
                  ))}
                </select>
              </label>

              <button
                className="secondary-button"
                disabled={busyAction === "attach-search-console" || !selectedSearchConsoleSite}
                type="button"
                onClick={handleAttachSearchConsole}
              >
                {busyAction === "attach-search-console" ? "Attaching..." : "Attach Search Console"}
              </button>

              {selectedLocation?.search_console_site_url ? (
                <p className="helper-text">Connected site: {selectedLocation.search_console_site_url}</p>
              ) : null}
            </div>

            <div className="integration-block">
              <div className="section-heading section-heading--compact">
                <h3>Google Ads</h3>
                <span>{isGoogleAdsReady ? "Customer attached" : "Not attached"}</span>
              </div>
              <label>
                Customer ID
                <input
                  placeholder="123-456-7890"
                  value={googleAdsCustomerId}
                  onChange={(event) => setGoogleAdsCustomerId(event.target.value)}
                />
              </label>

              <div className="button-row">
                <button
                  className="secondary-button"
                  disabled={busyAction === "attach-google-ads" || !googleAdsCustomerId.trim()}
                  type="button"
                  onClick={handleAttachGoogleAds}
                >
                  {busyAction === "attach-google-ads" ? "Attaching..." : "Attach Google Ads"}
                </button>
                <button
                  className="primary-button"
                  disabled={busyAction === "sync-google-ads" || !selectedLocation?.google_ads_customer_id}
                  type="button"
                  onClick={handleSyncGoogleAds}
                >
                  {busyAction === "sync-google-ads" ? "Syncing..." : "Sync Ads Data"}
                </button>
              </div>

              {selectedLocation?.google_ads_customer_id ? (
                <p className="helper-text">Connected customer: {selectedLocation.google_ads_customer_id}</p>
              ) : (
                <p className="helper-text">Use the Google Ads Customer ID to map paid media metrics to this website.</p>
              )}
            </div>

            <div className="audit-launch">
              <div>
                <strong>Combined site audit</strong>
                <span>GA4 powers the audit; Search Console and Google Ads add channel-level insights when connected.</span>
              </div>
              {isFullAuditReady ? (
                <Link className="primary-button link-button" href="/site-audit">
                  Launch Audit
                </Link>
              ) : (
                <button className="primary-button" disabled type="button">
                  Launch Audit
                </button>
              )}
            </div>
          </div>
        </section>

        <section className="data-section">
          <div className="section-heading">
            <h2>Social Integration</h2>
            <span>{isMetaReady ? "Meta connected" : "Setup required"}</span>
          </div>
          <div className="connect-form">
            <label>
              Location
              <select
                disabled={isLoading || locations.length === 0}
                value={selectedLocationId}
                onChange={(event) => setSelectedLocationId(event.target.value)}
              >
                {locations.map((location) => (
                  <option key={location.id} value={location.id}>
                    {location.name}
                  </option>
                ))}
              </select>
            </label>

            <button className="primary-button" disabled={busyAction === "meta-oauth"} type="button" onClick={handleConnectMeta}>
              {busyAction === "meta-oauth" ? "Opening Meta..." : "Connect Meta Account"}
            </button>

            <div className="connection-status-grid social-status-grid">
              <span className={`active-pill${isMetaReady ? "" : " active-pill--off"}`}>
                Facebook {isMetaReady ? "connected" : "not connected"}
              </span>
              <span className={`active-pill${isMetaReady ? "" : " active-pill--off"}`}>
                Instagram {isMetaReady ? "connected" : "not connected"}
              </span>
              <span className={`active-pill${isMetaReady ? "" : " active-pill--off"}`}>
                Threads {isMetaReady ? "connected" : "not connected"}
              </span>
            </div>

            <div className="integration-block">
              <div className="section-heading section-heading--compact">
                <h3>Meta Social Analytics</h3>
                <span>{isMetaReady ? "Account attached" : "Not attached"}</span>
              </div>

              <button
                className="secondary-button"
                disabled={busyAction === "meta-accounts"}
                type="button"
                onClick={handleLoadMetaAccounts}
              >
                {busyAction === "meta-accounts" ? "Loading..." : "Load Meta Accounts"}
              </button>

              <label>
                Meta Account
                <select value={selectedMetaAccountId} onChange={(event) => setSelectedMetaAccountId(event.target.value)}>
                  <option value="">Choose a Meta account</option>
                  {metaAccounts.map((account) => (
                    <option key={account.account_id} value={account.account_id}>
                      {account.name}
                      {account.instagram_business_account?.username ? ` - @${account.instagram_business_account.username}` : ""}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Manual Meta Account ID
                <input
                  placeholder="Meta Page, Business, Instagram or Threads account ID"
                  value={manualMetaAccountId}
                  onChange={(event) => setManualMetaAccountId(event.target.value)}
                />
              </label>

              <div className="button-row">
                <button
                  className="secondary-button"
                  disabled={busyAction === "attach-meta" || (!selectedMetaAccountId && !manualMetaAccountId.trim())}
                  type="button"
                  onClick={handleAttachMetaAccount}
                >
                  {busyAction === "attach-meta" ? "Attaching..." : "Attach Meta Account"}
                </button>
                <button
                  className="primary-button"
                  disabled={busyAction === "sync-meta-social" || !selectedLocation?.meta_account_id}
                  type="button"
                  onClick={handleSyncMetaSocial}
                >
                  {busyAction === "sync-meta-social" ? "Syncing..." : "Sync Social Analytics"}
                </button>
              </div>

              {selectedLocation?.meta_account_id ? (
                <p className="helper-text">Connected Meta account: {selectedLocation.meta_account_id}</p>
              ) : (
                <p className="helper-text">Connect Facebook, Instagram and Threads analytics from the Meta account linked to this location.</p>
              )}
            </div>
          </div>
        </section>
      </div>
    </AppShell>
  );
}

export default function ConnectPage() {
  return (
    <Suspense fallback={<main className="auth-loading"><span className="spinner" /></main>}>
      <ConnectPageContent />
    </Suspense>
  );
}

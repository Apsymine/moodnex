"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import AppShell from "@/components/AppShell";
import { Location, fetchLocations, syncLocationGa4 } from "@/lib/api";

export default function LocationsPage() {
  const [locations, setLocations] = useState<Location[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [syncingLocationId, setSyncingLocationId] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    fetchLocations()
      .then(setLocations)
      .catch(() => setError("Unable to load locations."))
      .finally(() => setIsLoading(false));
  }, []);

  async function handleSyncGa4(locationId: string) {
    setError("");
    setSuccess("");
    setSyncingLocationId(locationId);
    try {
      const response = await syncLocationGa4(locationId, 30);
      setSuccess(`${response.days_imported} days synced from GA4.`);
    } catch {
      setError("Unable to sync GA4 for this location.");
    } finally {
      setSyncingLocationId("");
    }
  }

  return (
    <AppShell>
      <div className="page-header">
        <div>
          <p className="eyebrow">Multi-site operations</p>
          <h1>Locations</h1>
          <p>Every tracked market and local website in the Moodnex workspace.</p>
        </div>
        <Link className="primary-button link-button" href="/connect">
          Add Location
        </Link>
      </div>

      {error ? <div className="alert">{error}</div> : null}
      {success ? <div className="success-alert">{success}</div> : null}

      <section className="data-section">
        <div className="section-heading">
          <h2>Location list</h2>
          <span>{locations.length} locations</span>
        </div>
        {isLoading ? (
          <div className="loading-card">Loading locations...</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Brand</th>
                  <th>City</th>
                  <th>Country</th>
                  <th>Website</th>
                  <th>GA4 Property</th>
                  <th>Search Console</th>
                  <th>Meta</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {locations.map((location) => (
                  <tr key={location.id}>
                    <td>{location.name}</td>
                    <td>{location.brand ?? "—"}</td>
                    <td>{location.city ?? "—"}</td>
                    <td>{location.country ?? "—"}</td>
                    <td>
                      {location.website ? (
                        <a href={location.website} rel="noreferrer" target="_blank">
                          {location.website.replace(/^https?:\/\//, "")}
                        </a>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td>{location.ga4_property_id ?? "—"}</td>
                    <td>{location.search_console_site_url ?? "—"}</td>
                    <td>{location.meta_account_id ?? "—"}</td>
                    <td>
                      <span className={`active-pill${location.is_active ? "" : " active-pill--off"}`}>
                        {location.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td>
                      <div className="table-actions">
                        <Link className="secondary-button compact-button" href={`/connect?location=${location.id}`}>
                          Integrations
                        </Link>
                        {location.ga4_property_id && location.search_console_site_url ? (
                          <Link className="secondary-button compact-button" href="/site-audit">
                            Audit
                          </Link>
                        ) : null}
                        <button
                          className="secondary-button compact-button"
                          disabled={!location.ga4_property_id || syncingLocationId === location.id}
                          type="button"
                          onClick={() => handleSyncGa4(location.id)}
                        >
                          {syncingLocationId === location.id ? "Syncing..." : "Sync GA4"}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </AppShell>
  );
}

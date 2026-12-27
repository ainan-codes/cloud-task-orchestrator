import React, { useState, useEffect } from "react";
import { api } from "../api.js";
import PageCombo from "./PageCombo.jsx";
import {
  BarChart3,
  TrendingUp,
  Eye,
  Heart,
  Film,
  RefreshCw,
} from "lucide-react";

function metricLabel(value) {
  return value == null ? "?" : value.toLocaleString();
}

function metricTotal(rows, key) {
  const reported = rows.filter((row) => row[key] != null);
  return reported.length ? reported.reduce((sum, row) => sum + row[key], 0) : null;
}

export default function Analytics({ pages, activePage, setActivePage }) {
  const [rows, setRows] = useState([]);
  const [msg, setMsg] = useState("");
  const [loading, setLoading] = useState(false);

  const [reloadVersion, setReloadVersion] = useState(0);

  useEffect(() => {
    if (!activePage) {
      setRows([]);
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setRows([]);
    setMsg("");
    api.analytics(activePage)
      .then((data) => {
        if (!cancelled) setRows(data || []);
      })
      .catch((error) => {
        if (!cancelled) setMsg(error.message || "Failed to load analytics.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [activePage, reloadVersion]);

  function reload() {
    setReloadVersion((value) => value + 1);
  }

  if (!pages || pages.length === 0) {
    return (
      <div className="view">
        <div className="page-header">
          <div>
            <div className="page-meta">AUDIT & ENGAGEMENT · PERFORMANCE METRICS</div>
            <h1 className="page-title">Analytics & Insights</h1>
          </div>
        </div>
        <div className="empty-state-card">
          <div className="empty-icon-wrap">
            <BarChart3 size={22} />
          </div>
          <h3 className="empty-title">No Pages Connected</h3>
          <p className="empty-desc">
            Connect a Facebook Page in the Pages tab and publish reels to inspect performance metrics.
          </p>
        </div>
      </div>
    );
  }

  const top = rows.find((row) => row.views != null);
  const totalViews = metricTotal(rows, "views");
  const totalLikes = metricTotal(rows, "likes");
  const measured = rows.filter((row) => row.captured_at).length;

  return (
    <div className="view">
      {/* Page Header */}
      <div className="page-header">
        <div>
          <div className="page-meta">AUDIT & ENGAGEMENT · PERFORMANCE METRICS</div>
          <h1 className="page-title">Analytics & Insights</h1>
          <p className="page-description">
            Review published posts and the metrics Meta has reported. A dash indicates unavailable data.
          </p>
        </div>
        <div className="page-actions" style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <div style={{ width: 280 }}>
            <PageCombo pages={pages} value={activePage} onChange={setActivePage} />
          </div>
          <button
            className="btn btn-secondary"
            disabled={loading || !activePage}
            onClick={reload}
            style={{ gap: 6 }}
          >
            <RefreshCw size={14} className={loading ? "spin" : ""} />
            <span>{loading ? "Loading..." : "Reload"}</span>
          </button>
        </div>
      </div>

      {msg && (
        <div className="banner" style={{ marginBottom: 20 }}>
          {msg}
        </div>
      )}

      {loading && rows.length === 0 ? (
        <div className="empty-state-card">
          <div className="empty-icon-wrap">
            <RefreshCw size={20} className="spin" />
          </div>
          <h3 className="empty-title">Loading Performance Insights…</h3>
          <p className="empty-desc">Loading published posts and recorded metrics.</p>
        </div>
      ) : rows.length === 0 ? (
        <div className="empty-state-card">
          <div className="empty-icon-wrap">
            <BarChart3 size={24} />
          </div>
          <h3 className="empty-title">No Performance Metrics Yet</h3>
          <p className="empty-desc">
            Published posts and their available metrics will appear here.
          </p>
          <button
            className="btn btn-secondary small"
            disabled={loading || !activePage}
            onClick={reload}
            style={{ gap: 6 }}
          >
            <RefreshCw size={13} className={loading ? "spin" : ""} />
            <span>{loading ? "Loading..." : "Reload"}</span>
          </button>
        </div>
      ) : (
        <>
          {/* Top KPI Cards Grid */}
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-header">
                <span className="kpi-label">Most Reel Plays</span>
                <TrendingUp size={16} className="kpi-icon" />
              </div>
              <div className="kpi-value">{metricLabel(top?.views)}</div>
              <div className="kpi-footer">Best performing asset</div>
            </div>

            <div className="kpi-card">
              <div className="kpi-header">
                <span className="kpi-label">Reported Reel Plays</span>
                <Eye size={16} className="kpi-icon" />
              </div>
              <div className="kpi-value">{metricLabel(totalViews)}</div>
              <div className="kpi-footer">Across posts with reported plays</div>
            </div>

            <div className="kpi-card">
              <div className="kpi-header">
                <span className="kpi-label">Reported Likes</span>
                <Heart size={16} className="kpi-icon" />
              </div>
              <div className="kpi-value">{metricLabel(totalLikes)}</div>
              <div className="kpi-footer">Likes and reactions</div>
            </div>

            <div className="kpi-card">
              <div className="kpi-header">
                <span className="kpi-label">Analytics Coverage</span>
                <Film size={16} className="kpi-icon" />
              </div>
              <div className="kpi-value">{measured} / {rows.length}</div>
              <div className="kpi-footer">Published posts with a metrics snapshot</div>
            </div>
          </div>

          {/* Performance Data Table */}
          <div className="section-header" style={{ marginTop: 24, marginBottom: 12 }}>
            <h2 className="section-title">Published Posts</h2>
            <span className="section-count">{rows.length} items</span>
          </div>

          <div className="table-card">
            <table>
              <thead>
                <tr>
                  <th>Asset / File Name</th>
                  <th>Posted (IST)</th>
                  <th style={{ textAlign: "right" }}>Plays</th>
                  <th style={{ textAlign: "right" }}>Likes</th>
                  <th style={{ textAlign: "right" }}>Comments</th>
                  <th style={{ textAlign: "right" }}>Shares</th>
                  <th style={{ textAlign: "right" }}>Reach</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={r.fb_creation_id || r.id || i}>
                    <td style={{ fontWeight: 600, color: "var(--text-primary)" }}>
                      {r.file_name || r.source_video_id || r.fb_creation_id}
                    </td>
                    <td className="mono" style={{ fontSize: 12 }}>
                      {r.posted_at_ist || "—"}
                    </td>
                    <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                      {metricLabel(r.views)}
                    </td>
                    <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                      {metricLabel(r.likes)}
                    </td>
                    <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                      {metricLabel(r.comments)}
                    </td>
                    <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                      {metricLabel(r.shares)}
                    </td>
                    <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>
                      {metricLabel(r.reach)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

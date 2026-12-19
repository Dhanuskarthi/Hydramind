import React, { useState, useEffect, useRef, lazy, Suspense } from "react";
import { MapContainer, TileLayer, ScaleControl, useMap } from "react-leaflet";
import RiskHeatmap from "./RiskHeatmap.jsx";
import WindParticleLayer from "./WindParticleLayer.jsx";
import OSMInfrastructureLayer from "./OSMInfrastructureLayer.jsx";
import SatellitePolygonLayer from "./SatellitePolygonLayer.jsx";
import SatelliteMetadataCard from "./SatelliteMetadataCard.jsx";
import LeftLayersPanel from "./LeftLayersPanel.jsx";
import DetailsDrawer from "./DetailsDrawer.jsx";
import AboutModal from "./AboutModal.jsx";
import { fetchModelStatus } from "../services/api.js";
import { getInitialLang, saveLang, t } from "../utils/i18n.js";
import { getBannerState, getInitialTheme, saveTheme } from "../utils/uiHelpers.js";

const RiskSummaryModal = lazy(() => import("./RiskSummaryModal.jsx"));
const AIPredictorModal = lazy(() => import("./AIPredictorModal.jsx"));
const SatelliteArchiveModal = lazy(() => import("./SatelliteArchiveModal.jsx"));
const FeedbackModal = lazy(() => import("./FeedbackModal.jsx"));

function MapController({ center, zoom, mapRef }) {
  const map = useMap();
  useEffect(() => {
    if (map) {
      mapRef.current = map;
      if (center) map.flyTo(center, zoom, { duration: 1.0 });
    }
  }, [center, zoom, map, mapRef]);
  return null;
}

const TILE_LAYERS = {
  osm: { url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", maxZoom: 19, maxNativeZoom: 19, className: "" },
  dark: { url: "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", maxZoom: 19, maxNativeZoom: 19, className: "dark-tiles" },
  satellite: { url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", maxZoom: 19, maxNativeZoom: 19, className: "" },
};

export default function MapView({
  center = [11.4064, 76.6932],
  zoom = 11,
  riskData,
  isDemoData = true,
  backendOffline = false,
  onRetry,
  unsupportedNotice = null,
  onDismissUnsupported,
  wakeElapsedSec = 0,
  lastUpdated = null,
  district = "Nilgiris",
  onLocationSelect,
  onSearchSubmit,
  onQuickCity,
  loading,
  alerts = [],
  villages = [],
  onSelectHistoricalEvent,
  activeHistoricalEvent,
  onClearHistoricalEvent,
}) {
  const [theme, setTheme] = useState(getInitialTheme);
  const [lang, setLang] = useState(getInitialLang);
  const [riskVisible, setRiskVisible] = useState(true);
  const [windParticlesVisible, setWindParticlesVisible] = useState(false);
  const [mapStyle, setMapStyle] = useState(() => (getInitialTheme() === "dark" ? "dark" : "osm"));
  const [layersOpen, setLayersOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [statusPopoverOpen, setStatusPopoverOpen] = useState(false);
  const [selectedCell, setSelectedCell] = useState(null);
  const [osmInfra, setOsmInfra] = useState({ hospitals: true, shelters: true, rivers: true });

  const [riskSummaryOpen, setRiskSummaryOpen] = useState(false);
  const [predictorOpen, setPredictorOpen] = useState(false);
  const [satModalOpen, setSatModalOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);
  const [feedbackOpen, setFeedbackOpen] = useState(false);

  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [modelStatus, setModelStatus] = useState(null);
  const [healthStatus, setHealthStatus] = useState(null);
  const mapRef = useRef(null);
  const searchRef = useRef(null);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    saveTheme(theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => {
      const next = prev === "light" ? "dark" : "light";
      setMapStyle((cur) => (cur === "satellite" ? "satellite" : next === "dark" ? "dark" : "osm"));
      return next;
    });
  };

  useEffect(() => {
    let active = true;
    fetchModelStatus().then((st) => {
      if (active && st) setModelStatus(st);
    });
    fetch("/health")
      .then((r) => (r.ok ? r.json() : null))
      .then((h) => {
        if (active && h) setHealthStatus(h);
      })
      .catch(() => {});
    return () => { active = false; };
  }, [isDemoData]);

  // Esc closes open modals, popovers, and drawers
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key !== "Escape") return;
      setAboutOpen(false);
      setFeedbackOpen(false);
      setRiskSummaryOpen(false);
      setPredictorOpen(false);
      setSatModalOpen(false);
      setStatusPopoverOpen(false);
      setSelectedCell(null);
      setShowSuggestions(false);
      setMobileMenuOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  // Nominatim search autocomplete
  useEffect(() => {
    if (!query.trim() || query.length < 2) {
      setSuggestions([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(query)}&limit=5&addressdetails=1`);
        if (!res.ok) return;
        const data = await res.json();
        setSuggestions(data || []);
        setShowSuggestions(true);
      } catch {}
    }, 300);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    const handleOutside = (e) => {
      if (searchRef.current && !searchRef.current.contains(e.target)) {
        setShowSuggestions(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  const banner = getBannerState({
    loading,
    isDemoData,
    backendOffline,
    wakeElapsedSec,
    lastUpdated,
  });

  const currentTile = TILE_LAYERS[mapStyle] || TILE_LAYERS.osm;

  const handleSearchKey = (e) => {
    if (e.key === "Enter" && query.trim()) {
      setShowSuggestions(false);
      onSearchSubmit?.(query.trim());
    }
  };

  const handleSelectSuggestion = (item) => {
    const name = item.address?.village || item.address?.suburb || item.address?.town || item.address?.city || item.display_name.split(",")[0];
    setQuery(name);
    setShowSuggestions(false);
    onLocationSelect?.({ name, lat: parseFloat(item.lat), lon: parseFloat(item.lon), type: item.type || "place" });
  };

  const activeView = riskSummaryOpen ? "summary" : predictorOpen ? "simulator" : satModalOpen ? "archive" : "map";

  return (
    <div className="clean-shell">
      {/* ── ONE SLIM TOP BAR ── */}
      <header className="clean-topbar">
        <div className="topbar-left">
          <div className="clean-brand">
            <span className="brand-dot" aria-hidden="true">🌊</span>
            <h1 className="brand-h1">HydraMind</h1>
            <span className="brand-badge">Prototype</span>
          </div>

          <div className="clean-search-wrap" ref={searchRef}>
            <input
              type="search"
              className="clean-search-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleSearchKey}
              onFocus={() => suggestions.length > 0 && setShowSuggestions(true)}
              placeholder={`Search district (active: ${district})…`}
              aria-label="Search city or district"
            />
            <div className="clean-quick-chips" role="group" aria-label="Quick districts">
              {["Nilgiris", "Wayanad", "Chennai"].map((city) => (
                <button
                  key={city}
                  type="button"
                  className={`clean-chip ${district.toLowerCase() === city.toLowerCase() ? "active" : ""}`}
                  onClick={() => onQuickCity?.(city)}
                >
                  {city}
                </button>
              ))}
            </div>

            {showSuggestions && suggestions.length > 0 && (
              <ul className="clean-suggestions" role="listbox">
                {suggestions.map((item, idx) => {
                  const mainName = item.address?.village || item.address?.suburb || item.address?.town || item.address?.city || item.display_name.split(",")[0];
                  return (
                    <li key={idx}>
                      <button type="button" className="clean-suggestion-btn" onClick={() => handleSelectSuggestion(item)}>
                        <strong>{mainName}</strong>
                        <span>{item.display_name}</span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </div>

        <nav className={`topbar-nav ${mobileMenuOpen ? "open" : ""}`} aria-label="Primary views">
          <button
            type="button"
            className={`clean-tab ${activeView === "map" ? "active" : ""}`}
            onClick={() => {
              setRiskSummaryOpen(false);
              setPredictorOpen(false);
              setSatModalOpen(false);
              setMobileMenuOpen(false);
            }}
          >
            {t(lang, "mapTab")}
          </button>
          <button
            type="button"
            className={`clean-tab ${activeView === "summary" ? "active" : ""}`}
            onClick={() => {
              setRiskSummaryOpen(true);
              setMobileMenuOpen(false);
            }}
          >
            {t(lang, "summaryTab")} {alerts.length > 0 ? `(${alerts.length})` : ""}
          </button>
          <button
            type="button"
            className={`clean-tab ${activeView === "simulator" ? "active" : ""}`}
            onClick={() => {
              setPredictorOpen(true);
              setMobileMenuOpen(false);
            }}
          >
            {t(lang, "simulatorTab")}
          </button>
          <button
            type="button"
            className={`clean-tab ${activeView === "archive" ? "active" : ""}`}
            onClick={() => {
              setSatModalOpen(true);
              setMobileMenuOpen(false);
            }}
          >
            {t(lang, "archiveTab")}
          </button>
        </nav>

        <div className="topbar-right">
          <div className="status-pill-wrap">
            <button
              type="button"
              className={`clean-status-pill is-${banner.mode}`}
              onClick={() => setStatusPopoverOpen((o) => !o)}
              aria-expanded={statusPopoverOpen}
              aria-live="polite"
            >
              <span className="status-dot-ind" aria-hidden="true" />
              <span>{banner.pillText}</span>
            </button>

            {statusPopoverOpen && (
              <div className="clean-popover" role="region" aria-label="Details and data provenance">
                <div className="popover-head">
                  <strong>Details &amp; Data Provenance</strong>
                  <button type="button" className="clean-icon-btn" onClick={() => setStatusPopoverOpen(false)} aria-label="Close details popover">✕</button>
                </div>
                <p className="popover-status-msg">{banner.badge}</p>
                {banner.detail && <p className="muted-caption">{banner.detail}</p>}
                {banner.showRetry && onRetry && (
                  <button type="button" className="clean-btn-secondary" onClick={onRetry}>
                    Retry Live API
                  </button>
                )}
                <dl className="popover-dl">
                  <div>
                    <dt>XGBoost (150m grid)</dt>
                    <dd>{modelStatus?.xgboost || "offline"}</dd>
                  </div>
                  <div>
                    <dt>LSTM (informational)</dt>
                    <dd>{modelStatus?.lstm || "offline"}</dd>
                  </div>
                  <div>
                    <dt>U-Net (Sentinel-1 SAR)</dt>
                    <dd>disabled (no weights)</dd>
                  </div>
                  <div>
                    <dt>Weights</dt>
                    <dd>0.00 LSTM / 1.00 XGBoost (validation-selected, synthetic labels)</dd>
                  </div>
                  <div>
                    <dt>Risk Thresholds</dt>
                    <dd>{healthStatus?.thresholds_status || "default (not tuned)"}</dd>
                  </div>
                  <div>
                    <dt>Data Providers</dt>
                    <dd>
                      Open-Meteo: {healthStatus?.data_providers?.open_meteo?.status || "active"} • IMERG/IMD: {healthStatus?.data_providers?.imd_or_gpm_imerg?.status || "not_configured"}
                    </dd>
                  </div>
                  <div>
                    <dt>Tracked Settlements</dt>
                    <dd>{villages.length} in {district}</dd>
                  </div>
                </dl>
              </div>
            )}
          </div>

          <button
            type="button"
            className="clean-icon-btn"
            onClick={() => {
              const next = lang === "en" ? "ta" : "en";
              setLang(next);
              saveLang(next);
            }}
            aria-label={`${t(lang, "langBadge")} — ${t(lang, "langToggleLabel")}`}
            title={t(lang, "langToggleLabel")}
          >
            {t(lang, "langBadge")}
          </button>

          <button
            type="button"
            className="clean-icon-btn"
            onClick={toggleTheme}
            aria-label={theme === "light" ? "Switch to dark theme" : "Switch to light theme"}
            title={theme === "light" ? "Switch to dark theme" : "Switch to light theme"}
          >
            {theme === "light" ? "🌙" : "☀️"}
          </button>

          <button
            type="button"
            className="clean-icon-btn mobile-menu-btn"
            onClick={() => setMobileMenuOpen((m) => !m)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileMenuOpen}
          >
            ☰
          </button>
        </div>
      </header>

      {/* ── MAIN FULL-BLEED MAP STAGE ── */}
      <main className="clean-map-stage">
        {loading && (
          <div className="clean-loading-pill" role="status" aria-live="polite">
            Live data is still loading - server is waking up{wakeElapsedSec > 0 ? ` (${wakeElapsedSec}s)` : ""}
          </div>
        )}

        {unsupportedNotice && (
          <div className="clean-notice-bar" role="status">
            <span>{unsupportedNotice}</span>
            {onDismissUnsupported && (
              <button type="button" className="clean-icon-btn" onClick={onDismissUnsupported} aria-label="Dismiss notice">✕</button>
            )}
          </div>
        )}

        <LeftLayersPanel
          isOpen={layersOpen}
          onToggleOpen={() => setLayersOpen((o) => !o)}
          riskVisible={riskVisible}
          onRiskToggle={setRiskVisible}
          windParticlesVisible={windParticlesVisible}
          onWindParticlesToggle={setWindParticlesVisible}
          osmInfra={osmInfra}
          onOsmInfraToggle={(k, v) => setOsmInfra((prev) => ({ ...prev, [k]: v }))}
          mapStyle={mapStyle}
          onMapStyleChange={setMapStyle}
        />

        <DetailsDrawer
          cell={selectedCell}
          isDemoData={isDemoData}
          lastUpdated={lastUpdated}
          temporalTrend={riskData?.temporal_trend ?? riskData?.pipeline_metadata?.temporal_trend}
          onClose={() => setSelectedCell(null)}
        />

        {activeHistoricalEvent && (
          <SatelliteMetadataCard event={activeHistoricalEvent} onClose={onClearHistoricalEvent} />
        )}

        <div className="clean-zoom-controls" role="group" aria-label="Map zoom controls">
          <button type="button" className="clean-zoom-btn" onClick={() => mapRef.current?.zoomIn()} aria-label="Zoom in">+</button>
          <button type="button" className="clean-zoom-btn" onClick={() => mapRef.current?.zoomOut()} aria-label="Zoom out">−</button>
        </div>

        <MapContainer
          center={center}
          zoom={zoom}
          minZoom={3}
          maxZoom={19}
          maxBounds={[[-85, -180], [85, 180]]}
          maxBoundsViscosity={1.0}
          style={{ height: "100%", width: "100%" }}
          zoomControl={false}
        >
          <MapController center={center} zoom={zoom} mapRef={mapRef} />
          <ScaleControl position="bottomleft" imperial={false} />
          <TileLayer
            key={mapStyle}
            url={currentTile.url}
            maxZoom={currentTile.maxZoom}
            maxNativeZoom={currentTile.maxNativeZoom}
            noWrap={true}
            subdomains="abc"
            className={currentTile.className ?? ""}
          />

          {windParticlesVisible && <WindParticleLayer center={center} mode="realtime" />}
          <OSMInfrastructureLayer district={district} center={center} visibleTypes={osmInfra} riskData={riskData} />
          <SatellitePolygonLayer polygons={activeHistoricalEvent?.inundation_polygons} />
          {riskVisible && <RiskHeatmap data={riskData?.risk_map} onSelectCell={setSelectedCell} />}
        </MapContainer>
      </main>

      {/* ── ONE-LINE PERSISTENT FOOTER DISCLAIMER ── */}
      <footer className="clean-footer">
        <span>{t(lang, "disclaimer")}</span>
        <button type="button" className="clean-link-btn" onClick={() => setAboutOpen(true)}>
          {t(lang, "aboutBtn")}
        </button>
        <button type="button" className="clean-link-btn" onClick={() => setFeedbackOpen(true)}>
          {t(lang, "feedbackBtn")}
        </button>
      </footer>

      {/* ── LAZY-LOADED MODALS ── */}
      <Suspense fallback={null}>
        {satModalOpen && (
          <SatelliteArchiveModal
            isOpen={satModalOpen}
            onClose={() => setSatModalOpen(false)}
            onSelectHistoricalEvent={onSelectHistoricalEvent}
          />
        )}
        {riskSummaryOpen && (
          <RiskSummaryModal
            isOpen={riskSummaryOpen}
            onClose={() => setRiskSummaryOpen(false)}
            riskData={riskData}
            district={district}
            isDemoData={isDemoData}
            alerts={alerts}
          />
        )}
        {predictorOpen && (
          <AIPredictorModal
            isOpen={predictorOpen}
            onClose={() => setPredictorOpen(false)}
            onApplyToMap={() => {
              onQuickCity?.("Coonoor");
              setRiskVisible(true);
            }}
          />
        )}
        {feedbackOpen && (
          <FeedbackModal
            isOpen={feedbackOpen}
            onClose={() => setFeedbackOpen(false)}
            district={district}
          />
        )}
      </Suspense>

      <AboutModal isOpen={aboutOpen} onClose={() => setAboutOpen(false)} />
    </div>
  );
}

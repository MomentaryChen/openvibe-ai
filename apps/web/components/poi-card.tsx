"use client";

import { Car, Clock, ExternalLink, Footprints, MapPin, Navigation } from "lucide-react";
import {
  buildDirectionsUrl,
  proximityLabel,
  resolveTripInfo,
  tripInfoDisclaimer
} from "../lib/trip-info";
import type { Poi } from "../types/poi";

type PoiCardProps = {
  poi: Poi;
  userLatitude?: number;
  userLongitude?: number;
};

export default function PoiCard({
  poi,
  userLatitude,
  userLongitude
}: PoiCardProps): JSX.Element {
  const score = Math.max(0, Math.min(1, poi.confidence_score));
  const scorePercent = Math.round(score * 100);
  const hasCoordinates = typeof poi.latitude === "number" && typeof poi.longitude === "number";
  const tripInfo = resolveTripInfo(poi, userLatitude, userLongitude);
  const locationLabel = tripInfo
    ? proximityLabel(tripInfo.distanceKm)
    : hasCoordinates
      ? "附近推薦"
      : "城市推薦";
  const mapQuery = hasCoordinates ? `${poi.latitude},${poi.longitude}` : poi.name;
  const googleMapsUrl = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(mapQuery)}`;
  const directionsUrl =
    typeof userLatitude === "number" && typeof userLongitude === "number"
      ? buildDirectionsUrl(userLatitude, userLongitude, poi)
      : null;
  const embedSrc = hasCoordinates
    ? `https://maps.google.com/maps?q=${poi.latitude},${poi.longitude}&z=15&output=embed`
    : `https://maps.google.com/maps?q=${encodeURIComponent(poi.name)}&z=15&output=embed`;

  return (
    <article className="relative overflow-hidden rounded-3xl border border-cyan-300/25 bg-white/[0.05] p-5 shadow-card backdrop-blur-xl sm:p-6">
      <div
        aria-hidden
        className="pointer-events-none absolute -right-8 -top-8 h-40 w-40 rounded-full bg-cyan-400/15 blur-3xl"
      />

      <div className="mb-5 flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h2 className="text-2xl font-semibold leading-snug text-white sm:text-[1.65rem]">{poi.name}</h2>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-white/50">
            <MapPin className="h-3.5 w-3.5 shrink-0" />
            {locationLabel}
          </p>
        </div>
        <span className="shrink-0 rounded-full border border-cyan-200/35 bg-cyan-300/10 px-3 py-1 text-xs font-medium tracking-wide text-cyan-100">
          {poi.type}
        </span>
      </div>

      {tripInfo ? (
        <div className="mb-5 rounded-2xl border border-cyan-300/20 bg-cyan-400/5 p-4">
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <p className="text-xs font-medium uppercase tracking-wider text-cyan-200/80">路程資訊</p>
            {tripInfo.distanceSource === "google" ? (
              <span className="rounded-full border border-emerald-400/30 bg-emerald-400/10 px-2 py-0.5 text-[10px] font-medium text-emerald-200">
                Google 路網
              </span>
            ) : null}
          </div>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-white/85">
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-4 w-4 text-cyan-300" />
              {tripInfo.distanceLabel}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Footprints className="h-4 w-4 text-cyan-300" />
              {tripInfo.walkingLabel}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Car className="h-4 w-4 text-cyan-300" />
              {tripInfo.drivingLabel}
            </span>
          </div>
          <p className="mt-2 flex items-start gap-1.5 text-xs leading-relaxed text-white/45">
            <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            {tripInfoDisclaimer(tripInfo.distanceSource)}
          </p>
        </div>
      ) : null}

      <div className="mb-5">
        <div className="mb-1.5 flex items-center justify-between text-xs">
          <span className="text-white/55">Vibe 匹配度</span>
          <span className="font-semibold text-cyan-200">{scorePercent}%</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-white/10">
          <div
            className="h-full rounded-full bg-gradient-to-r from-cyan-400 to-indigo-400 transition-all duration-500"
            style={{ width: `${scorePercent}%` }}
          />
        </div>
      </div>

      <p className="rounded-2xl border border-white/10 bg-black/30 p-4 text-[15px] leading-relaxed text-white/88">
        {poi.reason}
      </p>

      <div className="mt-5 space-y-3">
        <div className="overflow-hidden rounded-2xl border border-white/12 bg-black/30 ring-1 ring-white/5">
          <iframe
            title={`${poi.name} 地圖預覽`}
            src={embedSrc}
            className="h-48 w-full sm:h-52"
            loading="lazy"
            referrerPolicy="no-referrer-when-downgrade"
          />
        </div>

        <div className="flex flex-wrap gap-2">
          {directionsUrl ? (
            <a
              href={directionsUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-xl border border-indigo-300/40 bg-indigo-300/10 px-4 py-2.5 text-sm font-medium text-indigo-100 transition hover:border-indigo-300/60 hover:bg-indigo-300/20"
            >
              <Navigation className="h-4 w-4" />
              導航前往
            </a>
          ) : null}
          <a
            href={googleMapsUrl}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-2 rounded-xl border border-cyan-300/40 bg-cyan-300/10 px-4 py-2.5 text-sm font-medium text-cyan-100 transition hover:border-cyan-300/60 hover:bg-cyan-300/20"
          >
            <ExternalLink className="h-4 w-4" />
            在 Google Maps 開啟
          </a>
        </div>
      </div>
    </article>
  );
}

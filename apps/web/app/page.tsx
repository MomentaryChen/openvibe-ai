"use client";

import { Compass, Loader2, MapPin, Sparkles, UtensilsCrossed, Wand2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import RecommendPanel from "../components/recommend-panel";
import { RECOMMEND_API_URL } from "../lib/api-config";
import { getOrFetchCoordinates, readCachedCoordinates, refreshCoordinates } from "../lib/geolocation";
import type { Poi, PoiCategory, RecommendApiResponse } from "../types/poi";

type RecommendRequest = {
  mood_vibe: string;
  latitude: number;
  longitude: number;
  weather: string;
  category: PoiCategory;
};

const CATEGORY_OPTIONS: { value: PoiCategory; label: string; icon: typeof UtensilsCrossed }[] = [
  { value: "EATS", label: "美食", icon: UtensilsCrossed },
  { value: "ENTERTAINMENT", label: "娛樂", icon: Wand2 }
];

function sortRecommendations(response: RecommendApiResponse): Poi[] {
  return [...response.recommendations]
    .sort((a, b) => b.confidence_score - a.confidence_score)
    .slice(0, 3);
}

export default function HomePage(): JSX.Element {
  const resultsRef = useRef<HTMLElement | null>(null);
  const [moodVibe, setMoodVibe] = useState<string>("");
  const [category, setCategory] = useState<PoiCategory>("EATS");
  const [latitude, setLatitude] = useState<number>(25.03);
  const [longitude, setLongitude] = useState<number>(121.56);
  const [isLocating, setIsLocating] = useState<boolean>(true);
  const [locationReady, setLocationReady] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string>("");
  const [recommendations, setRecommendations] = useState<Poi[]>([]);
  const [cacheStatus, setCacheStatus] = useState<{ cached: boolean; executionTimeMs: number } | null>(null);

  const coordinateText = useMemo(
    () => `${latitude.toFixed(4)}°N, ${longitude.toFixed(4)}°E`,
    [latitude, longitude]
  );

  const isInteractionLocked = isLocating || isLoading;

  const applyCoordinates = (coordinates: { latitude: number; longitude: number }): void => {
    setLatitude(coordinates.latitude);
    setLongitude(coordinates.longitude);
    setLocationReady(true);
    setIsLocating(false);
  };

  useEffect(() => {
    let cancelled = false;

    const cached = readCachedCoordinates();
    if (cached) {
      applyCoordinates(cached);
      return;
    }

    const runAutoLocate = async (): Promise<void> => {
      setIsLocating(true);
      setLocationReady(false);
      const coordinates = await getOrFetchCoordinates();
      if (cancelled) {
        return;
      }
      applyCoordinates(coordinates);
    };

    void runAutoLocate();
    return () => {
      cancelled = true;
    };
  }, []);

  const detectLocation = async (): Promise<void> => {
    setIsLocating(true);
    setLocationReady(false);
    const coordinates = await refreshCoordinates();
    applyCoordinates(coordinates);
  };

  const resetResults = (): void => {
    setRecommendations([]);
    setCacheStatus(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const onSubmit = async (): Promise<void> => {
    if (isLocating) {
      return;
    }

    if (!moodVibe.trim()) {
      setError("請先輸入你的今日 vibe，系統才能更精準推薦。");
      return;
    }

    setError("");
    setIsLoading(true);

    const payload: RecommendRequest = {
      mood_vibe: moodVibe.trim(),
      latitude,
      longitude,
      weather: "unknown",
      category
    };

    try {
      const response = await fetch(RECOMMEND_API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Client-Source": "web",
        },
        body: JSON.stringify(payload)
      });

      if (!response.ok) {
        let detail = "recommend_api_failed";
        try {
          const errorBody = (await response.json()) as { detail?: string };
          if (typeof errorBody.detail === "string" && errorBody.detail.trim()) {
            detail = errorBody.detail;
          }
        } catch {
          // keep fallback detail text if response is not JSON
        }
        throw new Error(detail);
      }

      const data: RecommendApiResponse = (await response.json()) as RecommendApiResponse;
      const sorted = sortRecommendations(data);
      setRecommendations(sorted);
      setCacheStatus({
        cached: data.cached,
        executionTimeMs: data.execution_time_ms
      });

      if (data.cached) {
        console.info(`[Cache Hit! ⚡️ ${data.execution_time_ms}ms]`);
      }

      window.requestAnimationFrame(() => {
        resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    } catch (submitError) {
      console.error(submitError);
      const message = submitError instanceof Error ? submitError.message : "";
      setError(`暫時無法取得推薦：${message || "請稍後再試。"}`);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className="page-shell page-bg">
      <div
        aria-hidden
        className="pointer-events-none absolute -left-24 top-20 h-64 w-64 rounded-full bg-cyan-400/10 blur-3xl"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute -right-16 bottom-10 h-72 w-72 rounded-full bg-indigo-500/10 blur-3xl"
      />

      <div className="relative mx-auto flex w-full max-w-3xl flex-col gap-7 glass-panel p-6 sm:gap-8 sm:p-9">
        <header className="space-y-3">
          <p className="section-label">OpenVibe</p>
          <h1 className="bg-gradient-to-br from-white via-cyan-100 to-indigo-200 bg-clip-text text-3xl font-semibold leading-tight text-transparent sm:text-4xl">
            把你此刻的心情，轉成城市中的最佳去處
          </h1>
          <p className="max-w-xl text-sm leading-relaxed text-white/60">
            描述今天的 vibe，我們會依你的位置與心情，在同一頁推薦 1–3 個最適合的去處。
          </p>
        </header>

        <section className="space-y-3">
          <label htmlFor="mood-vibe" className="section-label">
            今日 vibe
          </label>
          <textarea
            id="mood-vibe"
            value={moodVibe}
            onChange={(event) => setMoodVibe(event.target.value)}
            rows={4}
            disabled={isInteractionLocked}
            aria-busy={isLocating}
            className="input-field text-[15px] leading-relaxed"
            placeholder="例如：今天下雨微涼，想找能放鬆聊天、有氣氛又不太吵的地方。"
          />
        </section>

        <section className="rounded-2xl border border-white/10 bg-black/25 p-4 sm:p-5">
          <div className="mb-3 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-400/10 text-cyan-300">
                <MapPin className="h-4 w-4" />
              </span>
              <div>
                <p className="text-sm font-medium text-white/90">目前位置</p>
                <p className="text-xs text-white/50">自動偵測後用於附近推薦</p>
              </div>
            </div>
            {locationReady ? (
              <span className="rounded-full border border-emerald-400/30 bg-emerald-400/10 px-2.5 py-1 text-xs text-emerald-200">
                已就緒
              </span>
            ) : null}
          </div>

          <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
            <div
              className="min-h-[52px] rounded-xl border border-white/10 bg-black/35 px-4 py-3"
              aria-live="polite"
              aria-busy={isLocating}
            >
              {isLocating ? (
                <div className="space-y-2">
                  <div className="flex items-center gap-2 text-sm text-cyan-100/90">
                    <Loader2 className="h-4 w-4 animate-spin text-cyan-300" />
                    正在取得你的位置…
                  </div>
                  <div className="h-2 w-3/4 max-w-xs animate-shimmer rounded-full bg-gradient-to-r from-white/5 via-white/20 to-white/5 bg-[length:200%_100%]" />
                </div>
              ) : (
                <p className="font-mono text-sm tracking-wide text-cyan-100/95">{coordinateText}</p>
              )}
            </div>

            <button
              type="button"
              onClick={() => void detectLocation()}
              disabled={isLocating}
              className="btn-ghost shrink-0"
            >
              {isLocating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Compass className="h-4 w-4" />}
              {isLocating ? "定位中" : "重新定位"}
            </button>
          </div>
        </section>

        <section className="space-y-3">
          <p className="section-label">探索類型</p>
          <div className="flex flex-wrap gap-3">
            {CATEGORY_OPTIONS.map(({ value, label, icon: Icon }) => {
              const active = category === value;
              return (
                <button
                  key={value}
                  type="button"
                  onClick={() => setCategory(value)}
                  disabled={isInteractionLocked}
                  className={`chip inline-flex items-center gap-2 ${active ? "chip-active" : "chip-idle"}`}
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </button>
              );
            })}
          </div>
        </section>

        {error ? (
          <p className="rounded-xl border border-rose-400/25 bg-rose-500/10 px-4 py-3 text-sm text-rose-200" role="alert">
            {error}
          </p>
        ) : null}

        {isLocating ? (
          <p className="text-center text-xs text-white/45">定位完成後即可開始探索</p>
        ) : null}

        <button
          type="button"
          onClick={() => void onSubmit()}
          disabled={isInteractionLocked}
          className="btn-primary w-full"
        >
          {isLoading ? <Loader2 className="h-5 w-5 animate-spin" /> : <Sparkles className="h-5 w-5" />}
          {isLoading ? "探索中…" : isLocating ? "等待定位中…" : "探索今日 Vibe"}
        </button>

        <section ref={resultsRef}>
          <RecommendPanel
            recommendations={recommendations}
            cacheStatus={cacheStatus}
            userLatitude={latitude}
            userLongitude={longitude}
            onExploreAgain={resetResults}
          />
        </section>
      </div>
    </main>
  );
}

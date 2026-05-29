"use client";

import { RefreshCcw, Sparkles } from "lucide-react";
import PoiCard from "./poi-card";
import type { Poi } from "../types/poi";

type RecommendPanelProps = {
  recommendations: Poi[];
  cacheStatus: { cached: boolean; executionTimeMs: number } | null;
  userLatitude?: number;
  userLongitude?: number;
  onExploreAgain: () => void;
};

/**
 * Render all recommendation cards in a single scrollable section.
 */
export default function RecommendPanel({
  recommendations,
  cacheStatus,
  userLatitude,
  userLongitude,
  onExploreAgain
}: RecommendPanelProps): JSX.Element {
  if (recommendations.length === 0) {
    return (
      <section className="rounded-2xl border border-dashed border-white/15 bg-black/20 px-6 py-10 text-center">
        <Sparkles className="mx-auto mb-3 h-8 w-8 text-cyan-300/60" />
        <p className="text-sm text-white/70">送出探索後，推薦結果會顯示在這裡</p>
      </section>
    );
  }

  return (
    <section className="space-y-5 border-t border-white/10 pt-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="section-label">Vibe 推薦</p>
          <h2 className="mt-1 text-xl font-semibold text-white">為你挑選的去處</h2>
        </div>
        <div className="flex items-center gap-3">
          {cacheStatus?.cached ? (
            <span className="rounded-full border border-cyan-300/35 bg-cyan-400/10 px-3 py-1 text-xs text-cyan-100">
              {`快取命中 ⚡ ${cacheStatus.executionTimeMs}ms`}
            </span>
          ) : null}
          <span className="text-sm text-white/55">共 {recommendations.length} 個</span>
        </div>
      </div>

      <ul className="flex flex-col gap-5">
        {recommendations.map((poi, index) => (
          <li key={`${poi.name}-${index}`}>
            <PoiCard poi={poi} userLatitude={userLatitude} userLongitude={userLongitude} />
          </li>
        ))}
      </ul>

      <button type="button" onClick={onExploreAgain} className="btn-ghost w-full sm:w-auto">
        <RefreshCcw className="h-4 w-4" />
        修改條件重新探索
      </button>
    </section>
  );
}

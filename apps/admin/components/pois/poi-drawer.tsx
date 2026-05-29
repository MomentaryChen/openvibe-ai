"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { Skeleton } from "@/components/ui/skeleton";
import { adminApi } from "@/lib/api-client";

type PoiDrawerProps = {
  poiId: number | null;
  onClose: () => void;
};

export function PoiDrawer({ poiId, onClose }: PoiDrawerProps): JSX.Element {
  const [poi, setPoi] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (poiId === null) {
      setPoi(null);
      return;
    }
    setLoading(true);
    void adminApi
      .getPoi(poiId)
      .then(setPoi)
      .finally(() => setLoading(false));
  }, [poiId]);

  return (
    <Modal open={poiId !== null} onClose={onClose} title={`POI #${poiId ?? ""}`}>
      {loading ? <Skeleton className="h-24 w-full" /> : null}
      {poi ? (
        <div className="space-y-3 text-sm">
          <p className="text-lg font-medium text-white">{String(poi.name)}</p>
          <p className="text-admin-muted">類型：{String(poi.type)}</p>
          <p className="text-admin-muted">
            座標：{Number(poi.latitude).toFixed(5)}, {Number(poi.longitude).toFixed(5)}
          </p>
          <p className="text-admin-muted">{String(poi.description)}</p>
          {poi.maps_url ? (
            <a
              href={String(poi.maps_url)}
              target="_blank"
              rel="noreferrer"
              className="text-admin-accent hover:underline"
            >
              在地圖上查看
            </a>
          ) : null}
          <Link href={`/pois/${poiId}`}>
            <Button variant="primary">完整編輯</Button>
          </Link>
        </div>
      ) : null}
    </Modal>
  );
}

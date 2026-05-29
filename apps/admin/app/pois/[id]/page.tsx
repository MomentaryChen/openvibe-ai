"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { TagInput } from "@/components/ui/tag-input";
import { useToast } from "@/components/ui/toast-provider";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";
import { labels } from "@/lib/labels.zh";

export default function PoiDetailPage(): JSX.Element {
  const params = useParams();
  const router = useRouter();
  const toast = useToast();
  const poiId: number = Number(params.id);

  const [name, setName] = useState("");
  const [type, setType] = useState("EATS");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [description, setDescription] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [mapsUrl, setMapsUrl] = useState("");

  useEffect(() => {
    if (Number.isNaN(poiId)) {
      return;
    }
    void adminApi.getPoi(poiId).then((poi) => {
      setName(String(poi.name ?? ""));
      setType(String(poi.type ?? "EATS"));
      setLatitude(String(poi.latitude ?? ""));
      setLongitude(String(poi.longitude ?? ""));
      setDescription(String(poi.description ?? ""));
      setTags((poi.vibe_tags as string[]) ?? []);
      setMapsUrl(String(poi.maps_url ?? ""));
    });
  }, [poiId]);

  async function handleSave(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    await adminApi.updatePoi(poiId, {
      name,
      type,
      latitude: Number(latitude),
      longitude: Number(longitude),
      description,
      vibe_tags: tags,
    });
    toast.success("已儲存");
  }

  async function handleDelete(): Promise<void> {
    if (!window.confirm("確定要軟刪除此 POI？")) {
      return;
    }
    await adminApi.deletePoi(poiId);
    toast.info("已軟刪除");
    router.push("/pois");
  }

  return (
    <RequireAuth>
      <AdminShell pageTitle={`POI #${poiId}`}>
        <Link href="/pois" className="text-sm text-admin-accent hover:underline">
          返回列表
        </Link>
        <div className="mt-4">
          <PageHeader title={`POI #${poiId}`} />
        </div>
        <form onSubmit={handleSave} className="max-w-xl space-y-4">
          <Input label="名稱" value={name} onChange={(e) => setName(e.target.value)} required />
          <label className="block text-sm text-admin-muted">
            類型
            <select
              value={type}
              onChange={(e) => setType(e.target.value)}
              className="mt-1 w-full rounded-md border border-admin-border bg-admin-bg px-3 py-2"
            >
              <option value="EATS">EATS</option>
              <option value="ENTERTAINMENT">ENTERTAINMENT</option>
            </select>
          </label>
          <div className="grid grid-cols-2 gap-4">
            <Input label="緯度" value={latitude} onChange={(e) => setLatitude(e.target.value)} required />
            <Input label="經度" value={longitude} onChange={(e) => setLongitude(e.target.value)} required />
          </div>
          <div>
            <p className="mb-1 text-sm text-admin-muted">Vibe 標籤</p>
            <TagInput value={tags} onChange={setTags} />
          </div>
          <label className="block text-sm text-admin-muted">
            描述
            <textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={4}
              className="mt-1 w-full rounded-md border border-admin-border bg-admin-bg px-3 py-2"
            />
          </label>
          {mapsUrl ? (
            <a href={mapsUrl} target="_blank" rel="noreferrer" className="text-admin-accent text-sm">
              在地圖上查看
            </a>
          ) : null}
          <div className="flex gap-2">
            <Button type="submit" variant="primary">
              {labels.actions.save}
            </Button>
            <Button type="button" variant="danger" onClick={() => void handleDelete()}>
              軟刪除
            </Button>
          </div>
        </form>
      </AdminShell>
    </RequireAuth>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { AdminShell } from "@/components/layout/admin-shell";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { TagInput } from "@/components/ui/tag-input";
import { useToast } from "@/components/ui/toast-provider";
import { RequireAuth } from "@/components/require-auth";
import { adminApi } from "@/lib/api-client";

export default function NewPoiPage(): JSX.Element {
  const router = useRouter();
  const toast = useToast();
  const [name, setName] = useState("");
  const [type, setType] = useState("EATS");
  const [latitude, setLatitude] = useState("25.033");
  const [longitude, setLongitude] = useState("121.565");
  const [description, setDescription] = useState("");
  const [tags, setTags] = useState<string[]>([]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    const created = await adminApi.createPoi({
      name,
      type,
      latitude: Number(latitude),
      longitude: Number(longitude),
      description: description || "No description available.",
      vibe_tags: tags,
    });
    toast.success("已建立 POI");
    router.push(`/pois/${created.id}`);
  }

  return (
    <RequireAuth>
      <AdminShell pageTitle="新增 POI">
        <Link href="/pois" className="text-sm text-admin-accent hover:underline">
          返回列表
        </Link>
        <PageHeader title="新增 POI" description="手動新增候選地點。" />
        <form onSubmit={handleSubmit} className="max-w-xl space-y-4">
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
          <Input
            label="描述"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <Button type="submit" variant="primary">
            建立
          </Button>
        </form>
      </AdminShell>
    </RequireAuth>
  );
}

import { redirect } from "next/navigation";

export default function LegacyLineCacheRedirect(): never {
  redirect("/cache?tab=line");
}

import { redirect } from "next/navigation";

export default function LegacySemanticCacheRedirect(): never {
  redirect("/cache?tab=semantic");
}

import { BriefView } from "@/components/BriefView";
import { SubscribeCta } from "@/components/SubscribeCta";
import { getLatestBrief } from "@/lib/brief";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Sample brief",
  description:
    "Public-signal sample brief for the Lake Houston / Deerbrook corridor with source links.",
};

export default async function BriefPage() {
  const brief = await getLatestBrief();
  return (
    <div className="shell page">
      <BriefView brief={brief} />
      <div style={{ marginTop: "2.5rem" }}>
        <h2 style={{ marginBottom: "0.5rem" }}>Get the weekly edition</h2>
        <SubscribeCta compact />
      </div>
    </div>
  );
}

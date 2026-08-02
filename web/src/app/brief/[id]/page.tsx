import { notFound } from "next/navigation";
import { BriefView } from "@/components/BriefView";
import { getLatestBrief } from "@/lib/brief";

export const dynamic = "force-dynamic";

type Props = { params: Promise<{ id: string }> };

export default async function BriefByIdPage({ params }: Props) {
  const { id } = await params;
  const brief = await getLatestBrief();
  if (brief.id !== id && id !== "latest") {
    notFound();
  }
  return (
    <div className="shell page">
      <BriefView brief={brief} />
    </div>
  );
}

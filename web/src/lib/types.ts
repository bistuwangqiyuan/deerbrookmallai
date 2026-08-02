export type SourceRef = {
  id: string;
  label: string;
  url: string;
  retrievedAt: string;
};

export type BriefItem = {
  headline: string;
  detail: string;
  sourceId: string;
  sourceUrl: string;
  retrievedAt: string;
};

export type BriefSection = {
  id: string;
  title: string;
  health: "ok" | "degraded" | "incomplete";
  note?: string;
  items: BriefItem[];
};

export type CorridorBrief = {
  id: string;
  corridor: string;
  title: string;
  weekLabel: string;
  generatedAt: string;
  status: "seed" | "live" | "partial";
  disclaimer: string;
  sources: SourceRef[];
  sections: BriefSection[];
};

export type WaitlistEntry = {
  email: string;
  createdAt: string;
  source: string;
};

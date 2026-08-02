import { loadSeedBrief, saveLatestBrief } from "./brief";
import type { BriefItem, BriefSection, CorridorBrief } from "./types";

const FETCH_MS = 8_000;

async function fetchText(url: string): Promise<string | null> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), FETCH_MS);
  try {
    const res = await fetch(url, {
      signal: ctrl.signal,
      headers: { "User-Agent": "CorridorSignalBot/0.1 (+https://corridorsignal.app)" },
      next: { revalidate: 0 },
    });
    if (!res.ok) return null;
    return await res.text();
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

function weekId(d = new Date()): string {
  const year = d.getUTCFullYear();
  const oneJan = new Date(Date.UTC(year, 0, 1));
  const day = Math.floor((d.getTime() - oneJan.getTime()) / 86_400_000);
  const week = Math.ceil((day + oneJan.getUTCDay() + 1) / 7);
  return `${year}-W${String(week).padStart(2, "0")}-lake-houston`;
}

function parseRssItems(xml: string, limit = 5): BriefItem[] {
  const items: BriefItem[] = [];
  const blocks = xml.split(/<item[\s>]/i).slice(1);
  for (const block of blocks) {
    if (items.length >= limit) break;
    const title = block.match(/<title><!\[CDATA\[(.*?)\]\]><\/title>|<title>(.*?)<\/title>/i);
    const link = block.match(/<link>(.*?)<\/link>/i);
    const desc = block.match(
      /<description><!\[CDATA\[(.*?)\]\]><\/description>|<description>(.*?)<\/description>/i,
    );
    const headline = (title?.[1] || title?.[2] || "").trim();
    const sourceUrl = (link?.[1] || "").trim();
    if (!headline || !sourceUrl) continue;
    const rawDetail = (desc?.[1] || desc?.[2] || "").replace(/<[^>]+>/g, "").trim();
    items.push({
      headline,
      detail: rawDetail.slice(0, 280) || "Headline from public RSS feed. Open the source URL for full context.",
      sourceId: "NEWS-RSS",
      sourceUrl,
      retrievedAt: new Date().toISOString().slice(0, 10),
    });
  }
  return items;
}

async function ingestNews(): Promise<BriefSection> {
  // Houston Chronicle local RSS (public). Failures degrade the section.
  const url = "https://www.houstonchronicle.com/rss/feed/News-Houston-Texas-270.php";
  const xml = await fetchText(url);
  if (!xml) {
    return {
      id: "news",
      title: "Local public news headlines",
      health: "incomplete",
      note: "RSS fetch failed or timed out. Section left incomplete — no synthetic headlines invented.",
      items: [],
    };
  }
  const items = parseRssItems(xml).filter((i) =>
    /humble|kingwood|atascocita|deerbrook|lake houston|fm 1960|harris/i.test(
      `${i.headline} ${i.detail}`,
    ),
  );
  const chosen = items.length > 0 ? items : parseRssItems(xml, 3);
  return {
    id: "news",
    title: "Local public news headlines",
    health: chosen.length ? "ok" : "degraded",
    note:
      items.length === 0
        ? "No corridor-keyword hits in the latest feed window; showing general Houston public headlines for context."
        : undefined,
    items: chosen,
  };
}

async function ingestPermits(): Promise<BriefSection> {
  const url =
    "https://www.gis.hctx.net/arcgishcpid/rest/services/Permits/ePermits_Report/FeatureServer/0?f=pjson";
  const body = await fetchText(url);
  if (!body) {
    return {
      id: "permits",
      title: "Public permits & development signals",
      health: "incomplete",
      note: "Harris County FeatureServer unreachable. Marked incomplete.",
      items: [],
    };
  }
  try {
    const json = JSON.parse(body) as { name?: string; maxRecordCount?: number };
    return {
      id: "permits",
      title: "Public permits & development signals",
      health: "ok",
      items: [
        {
          headline: `Harris County permits layer responsive${json.name ? `: ${json.name}` : ""}`,
          detail: `Endpoint returned metadata (maxRecordCount=${json.maxRecordCount ?? "n/a"}). Use the FeatureServer for jurisdiction-scoped queries; Humble city permits may live outside this layer.`,
          sourceId: "HC-PERMITS",
          sourceUrl:
            "https://www.gis.hctx.net/arcgishcpid/rest/services/Permits/ePermits_Report/FeatureServer/0",
          retrievedAt: new Date().toISOString().slice(0, 10),
        },
      ],
    };
  } catch {
    return {
      id: "permits",
      title: "Public permits & development signals",
      health: "degraded",
      note: "Endpoint responded but JSON parse failed.",
      items: [],
    };
  }
}

async function ingestMallPublic(): Promise<BriefSection> {
  const shop = await fetchText("https://www.shopdeerbrookmall.com/");
  const ggp = await fetchText(
    "https://www.ggp.com/en/our-properties/deerbrook-mall-250/",
  );
  const items: BriefItem[] = [];
  const day = new Date().toISOString().slice(0, 10);
  if (ggp) {
    items.push({
      headline: "Deerbrook Mall property page reachable",
      detail:
        "GGP/Brookfield public property page responded. Facts should be read on the source page; CorridorSignal does not claim partnership.",
      sourceId: "MALL-GGP",
      sourceUrl: "https://www.ggp.com/en/our-properties/deerbrook-mall-250/",
      retrievedAt: day,
    });
  }
  if (shop) {
    items.push({
      headline: "Deerbrook shopper site reachable",
      detail:
        "Official shopper site responded. Check directory/news pages directly for current store lists.",
      sourceId: "MALL-SHOP",
      sourceUrl: "https://www.shopdeerbrookmall.com/",
      retrievedAt: day,
    });
  }
  return {
    id: "mall_public",
    title: "Mall public directory & property facts",
    health: items.length ? "ok" : "incomplete",
    note: items.length ? undefined : "Mall public pages unreachable in this run.",
    items,
  };
}

function demographicsFromSeed(seed: CorridorBrief): BriefSection {
  return (
    seed.sections.find((s) => s.id === "demographics") ?? {
      id: "demographics",
      title: "Corridor demographics (public estimates)",
      health: "incomplete",
      items: [],
    }
  );
}

function poiFromSeed(seed: CorridorBrief): BriefSection {
  return (
    seed.sections.find((s) => s.id === "poi") ?? {
      id: "poi",
      title: "Open map / POI layer notes",
      health: "incomplete",
      items: [],
    }
  );
}

export type IngestResult = {
  brief: CorridorBrief;
  persisted: boolean;
  sectionHealth: Record<string, string>;
};

export async function runIngest(): Promise<IngestResult> {
  const seed = await loadSeedBrief();
  const [news, permits, mall] = await Promise.all([
    ingestNews(),
    ingestPermits(),
    ingestMallPublic(),
  ]);
  const demographics = demographicsFromSeed(seed);
  const poi = poiFromSeed(seed);

  const sections = [demographics, permits, mall, poi, news];
  const anyIncomplete = sections.some((s) => s.health !== "ok");
  const brief: CorridorBrief = {
    ...seed,
    id: weekId(),
    weekLabel: `Week of ${new Date().toISOString().slice(0, 10)}`,
    generatedAt: new Date().toISOString(),
    status: anyIncomplete ? "partial" : "live",
    sections,
    sources: [
      ...seed.sources.filter((s) => s.id !== "NEWS-RSS"),
      {
        id: "NEWS-RSS",
        label: "Houston Chronicle — Houston/Texas news RSS",
        url: "https://www.houstonchronicle.com/rss/feed/News-Houston-Texas-270.php",
        retrievedAt: new Date().toISOString().slice(0, 10),
      },
    ],
  };

  const persisted = await saveLatestBrief(brief);
  const sectionHealth = Object.fromEntries(
    sections.map((s) => [s.id, s.health]),
  );
  return { brief, persisted, sectionHealth };
}

import { readFile } from "node:fs/promises";
import path from "node:path";
import { REDIS_BRIEF_KEY } from "./constants";
import { getRedis } from "./redis";
import type { CorridorBrief } from "./types";

export async function loadSeedBrief(): Promise<CorridorBrief> {
  const filePath = path.join(
    process.cwd(),
    "content",
    "briefs",
    "seed-latest.json",
  );
  const raw = await readFile(filePath, "utf8");
  return JSON.parse(raw) as CorridorBrief;
}

export async function getLatestBrief(): Promise<CorridorBrief> {
  const redis = getRedis();
  if (redis) {
    try {
      const cached = await redis.get<CorridorBrief>(REDIS_BRIEF_KEY);
      if (cached && typeof cached === "object" && "id" in cached) {
        return cached;
      }
    } catch {
      // Fall through to seed — never invent signals on Redis failure.
    }
  }
  return loadSeedBrief();
}

export async function saveLatestBrief(brief: CorridorBrief): Promise<boolean> {
  const redis = getRedis();
  if (!redis) return false;
  await redis.set(REDIS_BRIEF_KEY, brief);
  return true;
}

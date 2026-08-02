export const PRODUCT_NAME = "CorridorSignal";
export const PRODUCT_TAGLINE =
  "Public-signal briefs for the Lake Houston / Deerbrook corridor.";
export const MONTHLY_PRICE_USD = 39;
export const CONTACT_EMAIL = "hello@corridorsignal.app";

export const DISCLAIMER_SHORT =
  "Information tool only — not investment advice, not a sales forecast, and not an official mall or landlord product.";

export const REDIS_BRIEF_KEY = "corridorsignal:brief:latest";
export const REDIS_WAITLIST_KEY = "corridorsignal:waitlist:emails";

/** Copy ban-list for compliance scans (case-insensitive). */
export const BANNED_PHRASES = [
  "investment advice",
  "buy this stock",
  "sell this stock",
  "foot traffic sensors",
  "official partner of brookfield",
  "official partner of ggp",
  "guaranteed sales lift",
  "we measure real foot traffic",
  "placer equivalent",
];

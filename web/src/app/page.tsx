import Link from "next/link";
import { SubscribeCta } from "@/components/SubscribeCta";
import { PRODUCT_NAME, PRODUCT_TAGLINE } from "@/lib/constants";

export default function HomePage() {
  return (
    <>
      <section className="shell hero">
        <h1 className="hero-brand">{PRODUCT_NAME}</h1>
        <p className="hero-lead">{PRODUCT_TAGLINE}</p>
        <div className="hero-actions">
          <Link href="/brief" className="btn btn-primary">
            View sample brief
          </Link>
          <a href="#get-brief" className="btn btn-ghost">
            Get weekly brief
          </a>
        </div>
        <p className="muted" style={{ maxWidth: "36rem", lineHeight: 1.5 }}>
          Public records, mall pages, and open map notes — linked to sources.
          No sensors. No investment recommendations. No landlord partnership
          claims.
        </p>
      </section>

      <section className="shell page" id="get-brief">
        <p className="eyebrow">Weekly delivery</p>
        <h2 style={{ marginTop: 0 }}>One corridor. Structured. Verifiable.</h2>
        <p className="lede">
          Each brief covers demographics estimates, public permits, mall
          directory/property pages, and open POI notes for the Lake Houston /
          Deerbrook area. Every item carries a source URL.
        </p>
        <SubscribeCta />
      </section>
    </>
  );
}

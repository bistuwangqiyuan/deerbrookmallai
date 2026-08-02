import { DISCLAIMER_SHORT, PRODUCT_NAME } from "@/lib/constants";

export const metadata = { title: "Disclaimer" };

export default function DisclaimerPage() {
  return (
    <div className="shell page prose">
      <h1>Disclaimer</h1>
      <p>
        <strong>{PRODUCT_NAME}</strong> is an information and research tooling
        product. {DISCLAIMER_SHORT}
      </p>
      <h2>No investment advice</h2>
      <p>
        Content is not investment, legal, tax, or professional advice. We do not
        provide recommendations to buy, sell, or hold any security or property
        interest. Decisions remain yours (or your licensed advisors).
      </p>
      <h2>No accuracy or outcome guarantees</h2>
      <p>
        Public sources change, endpoints fail, and estimates contain error. We
        mark degraded or incomplete sections rather than inventing signals. You
        must verify facts at the source URL before acting.
      </p>
      <h2>No official affiliation</h2>
      <p>
        References to Deerbrook Mall, GGP, Brookfield Properties, Harris County,
        or other entities are for geographic/context identification only and do
        not imply endorsement or partnership.
      </p>
      <h2>OpenStreetMap</h2>
      <p>
        Where map/POI material derives from OpenStreetMap, © OpenStreetMap
        contributors, ODbL. See{" "}
        <a href="https://www.openstreetmap.org/copyright">osm copyright</a>.
      </p>
    </div>
  );
}

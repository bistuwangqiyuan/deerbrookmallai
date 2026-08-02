import { SubscribeCta } from "@/components/SubscribeCta";
import { MONTHLY_PRICE_USD } from "@/lib/constants";

export const metadata = {
  title: "Pricing",
};

export default function PricingPage() {
  return (
    <div className="shell page">
      <p className="eyebrow">Simple subscription</p>
      <h1 style={{ marginTop: 0 }}>Corridor brief, delivered weekly</h1>
      <p className="lede">
        Built for independent retailers, small brokers, and local researchers
        who want structured public signals — not an enterprise foot-traffic
        panel.
      </p>
      <div className="pricing-grid">
        <div className="price-panel">
          <p className="eyebrow">Lake Houston corridor</p>
          <p className="amount">
            ${MONTHLY_PRICE_USD}
            <span style={{ fontSize: "1rem", color: "var(--muted)" }}>/mo</span>
          </p>
          <ul className="prose">
            <li>Weekly structured brief + archive access</li>
            <li>Read-only JSON API for the latest brief</li>
            <li>Merchant of Record billing (sales tax handled by platform)</li>
            <li>Cancel anytime; unconditional refund for the current month</li>
          </ul>
          <SubscribeCta compact />
        </div>
      </div>
    </div>
  );
}

import { WaitlistForm } from "./WaitlistForm";

export function SubscribeCta({ compact = false }: { compact?: boolean }) {
  const checkout = process.env.LEMONSQUEEZY_CHECKOUT_URL?.trim();

  if (checkout) {
    return (
      <div className={compact ? "cta-block compact" : "cta-block"}>
        <a
          href={checkout}
          className="btn btn-primary"
          rel="noopener noreferrer"
          target="_blank"
        >
          Subscribe — $39/mo
        </a>
        <p className="cta-note">
          Checkout via Lemon Squeezy (Merchant of Record). Cancel anytime.
        </p>
      </div>
    );
  }

  return (
    <div className={compact ? "cta-block compact" : "cta-block"}>
      <p className="cta-lead">
        Self-serve billing opens when checkout is configured. Join the waitlist
        for the weekly public-signal brief.
      </p>
      <WaitlistForm id={compact ? "waitlist-compact" : "waitlist-main"} />
    </div>
  );
}

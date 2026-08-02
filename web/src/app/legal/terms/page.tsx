import { CONTACT_EMAIL, MONTHLY_PRICE_USD, PRODUCT_NAME } from "@/lib/constants";

export const metadata = { title: "Terms" };

export default function TermsPage() {
  return (
    <div className="shell page prose">
      <h1>Terms of use</h1>
      <p>
        By using {PRODUCT_NAME}, you agree to use the brief and API as an
        information tool only, verify primary sources, and not rely on the
        service as investment advice.
      </p>
      <h2>License to use</h2>
      <p>
        We grant a limited, revocable license to access the public sample and,
        if subscribed, the weekly brief/API for your internal business use. Do
        not republish the full paid archive as a competing product.
      </p>
      <h2>Fees</h2>
      <p>
        Paid plans are priced at ${MONTHLY_PRICE_USD}/month unless otherwise
        stated at checkout. Billing is processed by a Merchant of Record. You
        may cancel anytime. We intend to offer an unconditional refund for the
        current billing month on request to {CONTACT_EMAIL}.
      </p>
      <h2>Acceptable use</h2>
      <ul>
        <li>No scraping behind logins or bypassing technical access controls</li>
        <li>No presenting our pages as an official mall or landlord product</li>
        <li>No using outputs to claim guaranteed commercial outcomes</li>
      </ul>
      <h2>Contact</h2>
      <p>{CONTACT_EMAIL}</p>
    </div>
  );
}

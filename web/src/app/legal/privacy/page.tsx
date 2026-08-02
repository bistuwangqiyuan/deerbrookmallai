import { CONTACT_EMAIL } from "@/lib/constants";

export const metadata = { title: "Privacy" };

export default function PrivacyPage() {
  return (
    <div className="shell page prose">
      <h1>Privacy</h1>
      <p>
        We minimize data. CorridorSignal does not collect device identifiers for
        foot-traffic analytics and does not sell personal information.
      </p>
      <h2>What we collect</h2>
      <ul>
        <li>Email address if you join the waitlist or subscribe</li>
        <li>Basic server logs needed to operate the site (IP, user agent)</li>
        <li>Payment data is handled by the Merchant of Record (e.g. Lemon Squeezy), not stored on our servers</li>
      </ul>
      <h2>What we do not collect</h2>
      <ul>
        <li>Mall sensor or Wi‑Fi probe data</li>
        <li>Mobile advertising IDs for visit panels</li>
        <li>Sensitive financial account credentials</li>
      </ul>
      <h2>Your requests</h2>
      <p>
        Email {CONTACT_EMAIL} to request deletion of your waitlist email. We will
        process requests within a reasonable time.
      </p>
      <p className="muted">This page is a practical notice, not legal advice.</p>
    </div>
  );
}

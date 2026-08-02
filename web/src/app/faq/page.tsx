export const metadata = { title: "FAQ" };

export default function FaqPage() {
  return (
    <div className="shell page prose">
      <h1>FAQ</h1>
      <h2>What is CorridorSignal?</h2>
      <p>
        A weekly public-signal brief for the Lake Houston / Deerbrook corridor.
        It structures links and facts from government estimates, public permit
        systems, mall public pages, and open map notes.
      </p>
      <h2>Do you sell foot-traffic or sensor data?</h2>
      <p>No. We do not use mall sensors, device panels, or proprietary visit graphs.</p>
      <h2>Is this investment advice?</h2>
      <p>
        No. Nothing on this site is a recommendation to buy or sell securities or
        real-estate investments. Verify every item at the cited source.
      </p>
      <h2>Are you affiliated with Brookfield / GGP / Deerbrook Mall?</h2>
      <p>
        No. We link to public property and shopper pages. We do not claim an
        official partnership.
      </p>
      <h2>How does billing work?</h2>
      <p>
        When checkout is enabled, payments go through Lemon Squeezy as Merchant
        of Record. Until then, join the waitlist.
      </p>
      <h2>Where is the API?</h2>
      <p>
        <a href="/api/v1/brief/latest">/api/v1/brief/latest</a> returns the latest
        brief as JSON, including the disclaimer and source list.
      </p>
    </div>
  );
}

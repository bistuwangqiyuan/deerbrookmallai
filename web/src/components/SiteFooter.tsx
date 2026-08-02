import Link from "next/link";
import { DISCLAIMER_SHORT, PRODUCT_NAME } from "@/lib/constants";

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="shell footer-inner">
        <p className="footer-brand">{PRODUCT_NAME}</p>
        <p className="footer-disclaimer">{DISCLAIMER_SHORT}</p>
        <div className="footer-links">
          <Link href="/legal/disclaimer">Disclaimer</Link>
          <Link href="/legal/privacy">Privacy</Link>
          <Link href="/legal/terms">Terms</Link>
          <Link href="/api/v1/brief/latest">API</Link>
        </div>
        <p className="footer-osm">
          Map/POI notes may reference{" "}
          <a
            href="https://www.openstreetmap.org/copyright"
            rel="noopener noreferrer"
            target="_blank"
          >
            © OpenStreetMap contributors
          </a>{" "}
          (ODbL).
        </p>
      </div>
    </footer>
  );
}

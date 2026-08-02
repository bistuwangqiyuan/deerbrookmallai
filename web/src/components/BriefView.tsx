import type { CorridorBrief } from "@/lib/types";

export function BriefView({ brief }: { brief: CorridorBrief }) {
  return (
    <article className="brief">
      <header className="brief-header">
        <p className="eyebrow">{brief.corridor}</p>
        <h1>{brief.title}</h1>
        <p className="brief-meta">
          {brief.weekLabel} · status <code>{brief.status}</code> · generated{" "}
          {new Date(brief.generatedAt).toISOString().slice(0, 10)}
        </p>
        <p className="brief-disclaimer">{brief.disclaimer}</p>
      </header>

      {brief.sections.map((section) => (
        <section key={section.id} className="brief-section">
          <div className="section-head">
            <h2>{section.title}</h2>
            <span className={`pill health-${section.health}`}>
              {section.health}
            </span>
          </div>
          {section.note ? <p className="section-note">{section.note}</p> : null}
          {section.items.length === 0 ? (
            <p className="empty-section">
              Signal incomplete — no items invented for this chapter.
            </p>
          ) : (
            <ul className="item-list">
              {section.items.map((item, idx) => (
                <li key={`${section.id}-${idx}`}>
                  <h3>{item.headline}</h3>
                  <p>{item.detail}</p>
                  <p className="item-source">
                    Source:{" "}
                    <a
                      href={item.sourceUrl}
                      rel="noopener noreferrer"
                      target="_blank"
                    >
                      {item.sourceId}
                    </a>{" "}
                    · retrieved {item.retrievedAt}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}

      <section className="brief-section">
        <h2>Source index</h2>
        <ul className="source-index">
          {brief.sources.map((s) => (
            <li key={s.id}>
              <a href={s.url} rel="noopener noreferrer" target="_blank">
                {s.label}
              </a>{" "}
              <span className="muted">({s.retrievedAt})</span>
            </li>
          ))}
        </ul>
      </section>
    </article>
  );
}

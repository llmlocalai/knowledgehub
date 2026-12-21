// Page title in the command center's style: a small label, a title with one word in red, a short brief, key figures.
export function PageHeader({ section, title, accent, description, meta = [], actions }: {
  section: string; title: string; accent?: string; description?: React.ReactNode; meta?: [string, React.ReactNode][]; actions?: React.ReactNode;
}) {
  return (
    <div>
      <div className="eyebrow">{section}</div>
      <h1 className="mt-2 text-4xl tracking-[-.01em]">{title}{accent && <> <em>{accent}</em></>}</h1>
      {description && <p className="lede mt-2.5">{description}</p>}
      {actions && <div className="mt-4 flex flex-wrap gap-2">{actions}</div>}
      {meta.length > 0 && (
        <dl className="card mt-5 grid grid-cols-2 border-[1.5px] md:grid-flow-col md:auto-cols-fr md:grid-cols-none">
          {meta.map(([k, v]) => (
            <div key={k} className="min-w-0 border-line px-4 py-3 not-last:border-r">
              <dt className="hud-label">{k}</dt>
              <dd className="num mt-1 text-brand">{v}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}

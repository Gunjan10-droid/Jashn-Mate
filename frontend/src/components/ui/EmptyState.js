export default function EmptyState({ icon: Icon, title, children }) {
  return (
    <div className="jm-empty">
      {Icon && <span className="jm-icon-tile"><Icon aria-hidden="true" /></span>}
      <div>
        <p className="jm-empty-title">{title}</p>
        {children && <p className="jm-muted">{children}</p>}
      </div>
    </div>
  );
}

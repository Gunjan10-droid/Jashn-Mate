export default function Badge({ children, tone = "neutral" }) {
  return <span className={"jm-badge jm-badge--" + tone}>{children}</span>;
}

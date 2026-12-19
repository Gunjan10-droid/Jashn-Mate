export default function FadeIn({ children, className = "" }) {
  return <div className={"jm-fade-in " + className}>{children}</div>;
}

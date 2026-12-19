export default function Card({ as: Element = "section", className = "", ...props }) {
  return <Element className={"jm-card " + className} {...props} />;
}

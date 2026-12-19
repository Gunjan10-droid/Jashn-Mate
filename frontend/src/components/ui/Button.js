import Link from "next/link";

export default function Button({
  children, href, variant = "secondary", className = "", type = "button", ...props
}) {
  const classes = "jm-button jm-button--" + variant + " " + className;

  return href
    ? <Link href={href} className={classes} {...props}>{children}</Link>
    : <button type={type} className={classes} {...props}>{children}</button>;
}

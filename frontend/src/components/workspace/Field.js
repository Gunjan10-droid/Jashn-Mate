export const fieldClass = "mt-1 block min-h-11 w-full min-w-0 rounded-md border border-[var(--jm-line)] px-3 py-2 text-sm";

export default function Field({ label, as: Element = "input", ...props }) {
  return <label className="min-w-0 text-sm font-medium">{label}<Element className={fieldClass} {...props} /></label>;
}

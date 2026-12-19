const colors = ["#FF5A5A", "#FFD24A", "#5FD4FF", "#7CE08A"];

export default function Lights({ count = 18 }) {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute left-0 right-0 top-0 flex justify-between px-3">
      {Array.from({ length: count }, (_, i) => {
        const c = colors[i % colors.length];
        return (
          <span
            key={i}
            className="bulb block h-4 w-3 rounded-full"
            style={{
              background: c,
              boxShadow: `0 0 12px ${c}`,
              marginTop: Math.round(Math.sin((i / (count - 1)) * Math.PI) * 14 + 4),
              animationDelay: `${(i % 6) * 0.3}s`,
            }}
          />
        );
      })}
    </div>
  );
}
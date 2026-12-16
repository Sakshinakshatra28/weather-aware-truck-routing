import { getRiskStyle } from "../utils/riskUtils";

export default function RiskIndicator({ level, size = "sm", showDot = true }) {
  const style = getRiskStyle(level);
  const sizeClasses =
    size === "xs"
      ? "px-2 py-0.5 text-[11px]"
      : size === "md"
      ? "px-3 py-1 text-xs"
      : "px-2.5 py-0.5 text-xs";

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold whitespace-nowrap ${style.bgClass} ${sizeClasses}`}
    >
      {showDot && (
        <span className={`h-1.5 w-1.5 rounded-full ${style.dotClass}`} />
      )}
      {style.label}
    </span>
  );
}

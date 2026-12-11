// Icon v3 từ Figma (src/assets/icons/*.svg), tô bằng mask để nhận màu chữ hiện tại (currentColor).
const urls = import.meta.glob<string>("../assets/icons/*.svg", { eager: true, query: "?url", import: "default" });

const ICONS = Object.fromEntries(
  Object.entries(urls).map(([path, url]) => [path.slice(path.lastIndexOf("/") + 1, -4), url]),
);

export type IconName =
  | "home" | "box" | "traffic" | "chart" | "cpu" | "sliders" | "external" | "plus" | "play" | "download"
  | "check" | "chevron" | "alert" | "inbox" | "refresh" | "swap" | "upload" | "rocket" | "sun" | "moon"
  | "arrow-right" | "lock" | "filter" | "clock" | "x" | "help" | "search";

export function Icon({ name, size = 16, className = "" }: { name: IconName; size?: number; className?: string }) {
  const mask = `url("${ICONS[name]}") center / contain no-repeat`;
  return (
    <span
      aria-hidden
      className={`inline-block shrink-0 bg-current ${className}`}
      style={{ width: size, height: size, mask, WebkitMask: mask }}
    />
  );
}

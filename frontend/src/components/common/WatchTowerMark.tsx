export function WatchTowerMark({ size = 24 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="WATCHTOWER Emblem"
    >
      <rect x="2" y="2" width="28" height="28" stroke="#FFE17C" strokeWidth="2" />
      <path d="M10 26L13 10H19L22 26H10Z" fill="#FFE17C" />
      <rect x="11" y="6" width="10" height="3" fill="#FFFFFF" />
      <circle cx="16" cy="16" r="2" fill="#171E19" />
    </svg>
  );
}

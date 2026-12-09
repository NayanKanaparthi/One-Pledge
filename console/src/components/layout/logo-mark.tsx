/** The OnePledge mark in the accent: a rounded square holding a filled one. Decorative. */
export function LogoMark({ size = 20 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 20 20" aria-hidden="true" focusable="false">
      <rect
        x="0.75"
        y="0.75"
        width="18.5"
        height="18.5"
        rx="5"
        fill="none"
        stroke="var(--accent)"
        strokeWidth="1.5"
      />
      <rect x="5.5" y="5.5" width="9" height="9" rx="2" fill="var(--accent)" />
    </svg>
  );
}

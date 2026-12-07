// Shared button styles (docs/layer3/DESIGN_DIRECTION.md section 3): 6px radius, one hairline, no
// shadow, a visible focus ring. Classes only; behaviour stays in each component.

const FOCUS = "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring";

/** A secondary button: white with a hairline. */
export const BUTTON = `inline-flex items-center justify-center gap-2 rounded-md border border-input bg-surface px-3 py-2 text-sm font-medium text-ink hover:bg-accent disabled:cursor-not-allowed disabled:opacity-50 ${FOCUS}`;

/** The screen's one primary action: ink on white text. */
export const PRIMARY_BUTTON = `inline-flex items-center justify-center gap-2 rounded-md border border-transparent bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-50 ${FOCUS}`;

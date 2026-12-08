// The preview's controls (design Preview): one button per step, which shows that step and pauses, a
// pause and play toggle, and the caption. The caption is announced only when the person moves the
// story, so autoplay does not talk over the sign-in form (SPEC_DECISIONS 153).
import { LINK_FOCUS } from "./focus";
import { fillAt } from "./parts";
import { CAPTIONS } from "./story";
import type { Preview } from "./use-preview";

export function PreviewControls({ preview }: { preview: Preview }) {
  const { step, playing, animate, toggle, show } = preview;
  return (
    <div className="relative mt-auto flex flex-col gap-2">
      <div className="flex items-center gap-1.5" role="group" aria-label="Steps">
        {CAPTIONS.map((caption, i) => (
          <button
            key={caption}
            type="button"
            className={`pv-dot group flex h-6 flex-1 cursor-pointer items-center rounded-sm ${LINK_FOCUS}`}
            aria-label={`Show step ${i + 1}`}
            aria-current={i === step ? "step" : undefined}
            data-fill={i === step ? fillAt(i, step, animate) : undefined}
            onClick={() => show(i)}
          >
            <span
              className={`block h-[3px] w-full overflow-hidden rounded-full transition-colors group-hover:bg-[#aba598] ${
                i === step ? "bg-[#dce4fc]" : i < step ? "bg-ink-2" : "bg-line-strong"
              }`}
            >
              <i />
            </span>
          </button>
        ))}
      </div>
      <div className="flex items-start gap-3.5">
        <button
          type="button"
          onClick={toggle}
          aria-label={playing ? "Pause the preview" : "Play the preview"}
          className={`grid size-9 shrink-0 cursor-pointer place-items-center rounded-lg border border-line-strong bg-surface transition hover:bg-subtle active:scale-[.98] ${LINK_FOCUS}`}
        >
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true" fill="currentColor">
            {playing ? (
              <>
                <rect x="3" y="2" width="3" height="10" rx="1" />
                <rect x="8" y="2" width="3" height="10" rx="1" />
              </>
            ) : (
              <path d="M4 2.5v9a.5.5 0 0 0 .77.42l7-4.5a.5.5 0 0 0 0-.84l-7-4.5A.5.5 0 0 0 4 2.5Z" />
            )}
          </svg>
        </button>
        <p
          aria-live={playing ? "off" : "polite"}
          className="min-h-[52px] flex-1 text-lg leading-[26px]"
        >
          <span className="mr-2.5 font-mono text-[13px] text-ink-2">{step + 1}/7</span>
          {CAPTIONS[step]}
        </p>
      </div>
    </div>
  );
}

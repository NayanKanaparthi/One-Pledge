// How the registry matched an alert (SPEC 7 scene 4; SPEC_DECISIONS 92), the console's version of
// "why this verdict" (DESIGN_DIRECTION 4.4): match kind, match basis, the fields that agreed and did
// not, and the bank's plain-words explanation with its source labelled, all as returned. The
// console decides nothing here: no score, no rule text, and only token kind names, never a value.
import { StatusPill } from "@/components/status/status-pill";
import { Tag } from "@/components/status/tag";

import type { Alert } from "./use-alerts";

/** The wording of `explanation_source` (`bank_agent.yaml` `Alert`): who wrote the explanation. */
const SOURCE_LABELS: Readonly<Record<Alert["explanation_source"], string>> = {
  TEMPLATE: "Written from a template",
  MODEL: "Written by a model",
};

function KindList({
  kinds,
  id,
  label,
  agreed,
}: {
  kinds: Alert["kinds_matched"];
  id: string;
  label: string;
  agreed: boolean;
}) {
  return (
    <div>
      <h3 className="mb-2 flex items-center gap-2 text-sm text-muted-foreground">
        <span
          aria-hidden="true"
          className={agreed ? "font-semibold text-good-fg" : "font-semibold text-neutral-fg"}
        >
          {agreed ? "=" : "≠"}
        </span>
        {label}
      </h3>
      {kinds.length === 0 ? (
        <p className="font-mono text-xs" data-testid={id}>
          none
        </p>
      ) : (
        <ul className="flex flex-wrap gap-1.5" data-testid={id}>
          {kinds.map((kind) => (
            <li key={kind}>
              <Tag value={kind} className={agreed ? "text-ink" : undefined} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function MatchDetail({ alert }: { alert: Alert }) {
  return (
    <section aria-labelledby="match-heading" className="op-card">
      <h2 id="match-heading" className="mb-4 text-lg font-semibold">
        How it matched
      </h2>
      <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-muted-foreground">Match</dt>
          <dd className="mt-1">
            <StatusPill value={alert.match_kind} testId="match-kind" />
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Match basis</dt>
          <dd className="mt-1">
            <Tag value={alert.match_basis} testId="match-basis" />
          </dd>
        </div>
      </dl>
      <div className="mt-5 grid gap-x-6 gap-y-4 border-t border-border pt-5 sm:grid-cols-2">
        <KindList
          kinds={alert.kinds_matched}
          id="kinds-matched"
          label="Fields that agreed"
          agreed
        />
        <KindList
          kinds={alert.kinds_not_matched}
          id="kinds-not-matched"
          label="Fields that did not agree"
          agreed={false}
        />
      </div>
      <div className="mt-5 border-t border-border pt-5">
        <h3 className="text-sm text-muted-foreground">Explanation from the bank</h3>
        <p className="mt-2 max-w-prose text-[15px] leading-relaxed" data-testid="alert-explanation">
          {alert.explanation_text}
        </p>
        <p className="mt-2 text-xs text-muted-foreground" data-testid="explanation-source">
          {SOURCE_LABELS[alert.explanation_source]} ({alert.explanation_source})
        </p>
      </div>
    </section>
  );
}

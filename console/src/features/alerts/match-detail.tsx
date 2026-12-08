// How the registry matched an alert (SPEC 7 scene 4; SPEC_DECISIONS 92), the console's version of
// "why this verdict": the fields that agreed and did not, and the bank's plain-words explanation
// with its source labelled, all as returned. Match kind and basis lead the banner above. The console
// decides nothing here: no score, no rule text, and only token kind names, never a value.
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
      <h3 className="mb-3 text-sm leading-5 text-ink-2">{label}</h3>
      {kinds.length === 0 ? (
        <p className="font-mono text-sm" data-testid={id}>
          none
        </p>
      ) : (
        <ul className="flex flex-wrap gap-2" data-testid={id}>
          {kinds.map((kind) => (
            <li key={kind}>
              <Tag value={kind} mark={agreed ? "agreed" : "not-agreed"} />
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function MatchDetail({ alert }: { alert: Alert }) {
  return (
    <section aria-labelledby="match-heading" className="op-card p-7">
      <h2 id="match-heading" className="mb-6 text-xl leading-7 font-semibold">
        How it matched
      </h2>
      <div className="grid gap-x-8 gap-y-5 sm:grid-cols-2">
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
      <div className="mt-6 border-t border-line pt-6">
        <h3 className="text-sm leading-5 text-ink-2">Explanation from the bank</h3>
        <p
          className="mt-3 max-w-[42rem] rounded-[10px] bg-subtle px-5 py-4 text-[15px] leading-6"
          data-testid="alert-explanation"
        >
          {alert.explanation_text}
        </p>
        <p
          className="mt-3 flex flex-wrap items-center gap-2 text-sm text-ink-2"
          data-testid="explanation-source"
        >
          {SOURCE_LABELS[alert.explanation_source]}{" "}
          <Tag>
            <span className="sr-only">(</span>
            {alert.explanation_source}
            <span className="sr-only">)</span>
          </Tag>
        </p>
      </div>
    </section>
  );
}

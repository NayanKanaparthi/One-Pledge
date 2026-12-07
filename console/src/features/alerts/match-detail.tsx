// How the registry matched an alert (SPEC 7 scene 4; SPEC_DECISIONS 92): match kind, match basis,
// the fields that agreed and did not, and the bank's plain-words explanation, all as returned. The
// console decides nothing here: it names no rule and reads no token value, only token kind names.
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
}: {
  kinds: Alert["kinds_matched"];
  id: string;
  label: string;
}) {
  return (
    <div>
      <h3 className="text-muted-foreground text-sm">{label}</h3>
      {kinds.length === 0 ? (
        <p className="font-mono text-xs" data-testid={id}>
          none
        </p>
      ) : (
        <ul className="font-mono text-xs" data-testid={id}>
          {kinds.map((kind) => (
            <li key={kind}>{kind}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function MatchDetail({ alert }: { alert: Alert }) {
  return (
    <section aria-labelledby="match-heading" className="mt-6">
      <h2 id="match-heading" className="mb-2 text-lg font-semibold">
        How it matched
      </h2>
      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-muted-foreground">Match</dt>
          <dd className="font-mono text-xs" data-testid="match-kind">
            {alert.match_kind}
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Match basis</dt>
          <dd className="font-mono text-xs" data-testid="match-basis">
            {alert.match_basis}
          </dd>
        </div>
      </dl>
      <div className="mt-3 grid gap-x-6 gap-y-3 sm:grid-cols-2">
        <KindList kinds={alert.kinds_matched} id="kinds-matched" label="Fields that agreed" />
        <KindList
          kinds={alert.kinds_not_matched}
          id="kinds-not-matched"
          label="Fields that did not agree"
        />
      </div>
      <h3 className="text-muted-foreground mt-4 text-sm">Explanation</h3>
      <p className="max-w-prose text-sm" data-testid="alert-explanation">
        {alert.explanation_text}
      </p>
      <p className="text-muted-foreground mt-1 text-xs" data-testid="explanation-source">
        {SOURCE_LABELS[alert.explanation_source]} ({alert.explanation_source})
      </p>
    </section>
  );
}

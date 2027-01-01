import { Section } from "@/components/shield/shared"
import benchmarks from "@/research/results/benchmarks/metrics.json"
import experiments from "@/research/results/experiments/metrics.json"
import faces from "@/research/face_comparison/results.json"
import risk from "@/research/results/risk_models/metrics.json"

const percent = (share: number): string => `${(100 * share).toFixed(1)}%`

function Table({ caption, head, rows }: { caption: string; head: string[]; rows: (string | number)[][] }): React.JSX.Element {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <caption className="mb-3 text-left text-slate-400">{caption}</caption>
        <thead>
          <tr className="border-b border-slate-700 text-slate-400">
            {head.map((name) => (
              <th key={name} scope="col" className="py-2 pr-4 font-medium">
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, ...values]) => (
            <tr key={name} className="border-b border-slate-800">
              <th scope="row" className="py-2 pr-4 font-normal text-slate-200">
                {name}
              </th>
              {values.map((value, index) => (
                <td key={index} className="py-2 pr-4 tabular-nums">
                  {value}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

const of = ([part, whole]: number[]): string => `${part} of ${whole}`

const RISK = [
  ["Simple rule", risk.test.all.simple_rule],
  ["Logistic regression", risk.test.all.logistic_regression],
  ["XGBoost", risk.test.all.xgboost],
  ["Neural network", risk.test.all.neural_network],
] as const

const STRATEGIES = [
  ["Fixed order", "fixed_order"],
  ["Hand-written rules", "rule_order"],
  ["Information gain", "information_gain"],
  ["Information gain per second", "gain_per_second"],
] as const

const LEVELS = [
  ["Asking on suspicious and first visits", experiments.operating_points.usual.strategies],
  ["Asking on every visit", experiments.operating_points.strict.strategies],
] as const

export const TIMINGS = [
  ["Whole session, required checks only", benchmarks.operations.session["0"]],
  ["Whole session, with a face photo", benchmarks.operations.session_with_photo["640"]],
  ["Wallet signs the request", benchmarks.operations.wallet_signing_js["0"]],
  ["All seven credential checks", benchmarks.operations.credential_full_check["0"]],
] as const

export function TimingTable(): React.JSX.Element {
  return (
    <Table
      caption={`Measured on an Apple M1, ${benchmarks.trials.toLocaleString("en")} trials. Computing time only, in milliseconds. The time people take is not included.`}
      head={["Operation", "Median", "95th percentile"]}
      rows={TIMINGS.map(([name, r]) => [name, r.median_ms.toFixed(1), r.p95_ms.toFixed(1)])}
    />
  )
}

/** Saved results of the experiments, read from their files when the app is built. */
export default function ResearchView(): React.JSX.Element {
  return (
    <div className="space-y-6 text-slate-300">
      <Section title="Speed (measured)">
        <TimingTable />
      </Section>
      <Section title="Scanning the QR codes (test camera)">
        <p className="text-sm">
          {benchmarks.qr_scans.scans} complete scans of {benchmarks.qr_scans.codes.join(" or ")} codes took a median of{" "}
          {(benchmarks.qr_scans.scan_ms.median / 1000).toFixed(1)} seconds. {benchmarks.qr_scans.note} Most of this is the
          time each code is shown, {benchmarks.qr_scans.milliseconds_per_code_shown} ms.
        </p>
      </Section>
      <Section title="Risk models (simulated sessions)">
        <Table
          caption="Test sessions that passed every required check, at thresholds matched to the simple rule's validation false alarm rate. This comparison was added after earlier use of the test set."
          head={["Model", "Attacks caught", "Genuine sessions flagged"]}
          rows={RISK.map(([name, r]) => {
            const c = r.at_the_rules_rate.confusion
            return [
              name,
              of([c.attack_flagged, c.attack_flagged + c.attack_missed]),
              of([c.genuine_flagged, c.genuine_flagged + c.genuine_passed]),
            ]
          })}
        />
        <p className="mt-4 text-sm">No trained model caught more attacks than the simple rule.</p>
      </Section>
      <Section title="Final comparison (simulated sessions, assumed times)">
        <div className="space-y-6">
          {LEVELS.map(([title, found]) => (
            <Table
              key={title}
              caption={`${title}. ${experiments.sessions.toLocaleString("en")} sessions of people not used before. Wallet attacks are those that pass every required check. Reviews are counted over genuine sessions that passed every required check.`}
              head={["Strategy", "Wallet attacks granted", "Genuine sent to review", "Extra prompts per 100", "Extra seconds, mean"]}
              rows={STRATEGIES.map(([name, key]) => [
                name,
                percent(found[key].false_acceptance_wallet.mean),
                percent(found[key].served_sent_to_review.mean),
                (100 * found[key].optional_prompts.mean).toFixed(1),
                found[key].extra_seconds.mean.toFixed(1),
              ])}
            />
          ))}
        </div>
        <p className="mt-4 text-sm">
          Information gain did exactly the same as the hand-written rules. Per second, it was worse. No session was
          granted without every required check.
        </p>
      </Section>
      <Section title="Face check (computer-rendered faces)">
        <p className="text-sm">
          {faces.test.people} rendered people: {percent(faces.test.false_match_rate)} of pairs of different people were
          matched by mistake, and {percent(faces.test.false_non_match_rate)} of pairs of the same person were not
          recognised. It has not been measured on real people.
        </p>
      </Section>
      <Section title="Not available yet">
        <ul className="list-disc space-y-1 pl-5 text-sm">
          <li>How long a real camera takes to open, and to read codes that a person holds up.</li>
          <li>How long people take to reply, show a card or have a photo taken.</li>
          <li>How long a manual review takes.</li>
        </ul>
      </Section>
    </div>
  )
}

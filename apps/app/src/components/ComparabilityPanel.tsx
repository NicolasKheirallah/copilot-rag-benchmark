import {
  CheckmarkCircleRegular,
  ErrorCircleRegular,
  WarningRegular,
} from "@fluentui/react-icons";
import type { ComparabilityCheck, ComparabilityReport } from "../api/types";
import { ToneBadge } from "./ui";

function tone(report: ComparabilityReport): "success" | "warning" | "danger" {
  if (report.status === "comparable") return "success";
  if (report.status === "limited") return "warning";
  return "danger";
}

function statusLabel(report: ComparabilityReport): string {
  if (report.status === "comparable") return "Comparable";
  if (report.status === "limited") return "Limited comparability";
  return "Not comparable";
}

function CheckIcon({ check }: { check: ComparabilityCheck }) {
  if (check.passed) return <CheckmarkCircleRegular className="check-pass" aria-hidden />;
  if (check.severity === "blocker") return <ErrorCircleRegular className="check-blocker" aria-hidden />;
  return <WarningRegular className="check-warning" aria-hidden />;
}

function CheckRow({ check }: { check: ComparabilityCheck }) {
  return (
    <li className={`comparability-check ${check.passed ? "is-pass" : "is-failed"}`}>
      <CheckIcon check={check} />
      <div className="comparability-check-copy">
        <div className="comparability-check-title">
          {check.title}
          {!check.passed && check.impact === "blocks_ranking" ? (
            <ToneBadge tone="danger">blocks rankings</ToneBadge>
          ) : null}
          {!check.passed && check.impact !== "blocks_ranking" ? (
            <ToneBadge tone="neutral">diagnostic</ToneBadge>
          ) : null}
        </div>
        <p>{check.detail}</p>
        {!check.passed && check.remediation ? (
          <p className="comparability-remediation">
            <strong>How to resolve:</strong> {check.remediation}
          </p>
        ) : null}
      </div>
    </li>
  );
}

export function ComparabilityPanel({
  report,
  headingLevel = "h2",
}: {
  report: ComparabilityReport;
  headingLevel?: "h2" | "h3";
}) {
  const failed = report.checks.filter((check) => !check.passed);
  const passed = report.checks.filter((check) => check.passed);
  const Heading = headingLevel;

  return (
    <section className={`comparability-panel comparability-${report.status}`} aria-label="Comparability checks">
      <div className="comparability-head">
        <div>
          <div className="comparability-title-row">
            <Heading className="section-title">Comparability</Heading>
            <ToneBadge tone={tone(report)}>{statusLabel(report)}</ToneBadge>
            <span className="comparability-ranking-state">
              {report.rankings_allowed ? "Rankings allowed within limitations" : "Rankings withheld"}
            </span>
          </div>
          <p className="comparability-summary">{report.summary}</p>
        </div>
      </div>
      {failed.length > 0 ? (
        <ul className="comparability-check-list">
          {failed.map((check) => (
            <CheckRow key={check.id} check={check} />
          ))}
        </ul>
      ) : null}
      {passed.length > 0 ? (
        <details className="comparability-passed">
          <summary>
            {passed.length} passed {passed.length === 1 ? "check" : "checks"}
          </summary>
          <ul className="comparability-check-list">
            {passed.map((check) => (
              <CheckRow key={check.id} check={check} />
            ))}
          </ul>
        </details>
      ) : null}
    </section>
  );
}

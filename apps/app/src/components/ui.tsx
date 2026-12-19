import {
  Badge,
  Button,
  MessageBar,
  MessageBarBody,
  MessageBarTitle,
  Spinner,
} from "@fluentui/react-components";
import {
  CheckmarkRegular,
  CopyRegular,
  ErrorCircleRegular,
} from "@fluentui/react-icons";
import { useEffect, useState, type ReactNode } from "react";
import type { StatusTone } from "../lib/format";

export function ToneBadge({
  tone,
  children,
  size = "small",
}: {
  tone: StatusTone;
  children: ReactNode;
  size?: "small" | "medium";
}) {
  const color =
    tone === "brand"
      ? "brand"
      : tone === "success"
        ? "success"
        : tone === "warning"
          ? "warning"
          : tone === "danger"
            ? "danger"
            : "subtle";
  return (
    <Badge appearance="tint" color={color} size={size} className="tone-badge">
      {children}
    </Badge>
  );
}

export function PageHeader({
  eyebrow,
  title,
  subtitle,
  actions,
}: {
  eyebrow?: string;
  title: string;
  subtitle?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="page-header">
      <div className="page-heading-copy">
        {eyebrow ? <div className="page-eyebrow">{eyebrow}</div> : null}
        <h1 className="page-title">{title}</h1>
        {subtitle ? <p className="page-subtitle">{subtitle}</p> : null}
      </div>
      {actions ? <div className="page-actions">{actions}</div> : null}
    </header>
  );
}

export function SectionHeader({
  title,
  note,
  actions,
  as: Heading = "h2",
}: {
  title: string;
  note?: ReactNode;
  actions?: ReactNode;
  as?: "h2" | "h3";
}) {
  return (
    <div className="section-heading">
      <div className="section-heading-copy">
        <Heading className="section-title">{title}</Heading>
        {note ? <span className="section-note">{note}</span> : null}
      </div>
      {actions ? <div className="section-actions">{actions}</div> : null}
    </div>
  );
}

export function InlineNotice({
  intent,
  title,
  children,
  className = "",
}: {
  intent: "info" | "warning" | "error" | "success";
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <MessageBar intent={intent} className={`inline-notice ${className}`}>
      <MessageBarBody>
        {title ? <MessageBarTitle>{title}</MessageBarTitle> : null}
        {children}
      </MessageBarBody>
    </MessageBar>
  );
}

export function LoadingBlock({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="state-block" role="status" aria-live="polite">
      <Spinner size="small" label={label} />
    </div>
  );
}

export function ErrorBlock({
  title = "Could not load this view",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="state-block state-block-error" role="alert">
      <ErrorCircleRegular className="state-icon" />
      <div>
        <div className="state-title">{title}</div>
        <p className="state-message">{message}</p>
        {onRetry ? (
          <Button appearance="secondary" onClick={onRetry}>
            Try again
          </Button>
        ) : null}
      </div>
    </div>
  );
}

export function EmptyBlock({
  icon,
  title,
  children,
  action,
}: {
  icon?: ReactNode;
  title: string;
  children?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="state-block state-block-empty">
      {icon ? <div className="state-icon">{icon}</div> : null}
      <div>
        <div className="state-title">{title}</div>
        {children ? <div className="state-message">{children}</div> : null}
        {action ? <div className="state-action">{action}</div> : null}
      </div>
    </div>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="kbd">{children}</kbd>;
}

export function CopyButton({
  value,
  label = "Copy JSON",
  disabled = false,
}: {
  value: string;
  label?: string;
  disabled?: boolean;
}) {
  const [copied, setCopied] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timer = window.setTimeout(() => setCopied(false), 2200);
    return () => window.clearTimeout(timer);
  }, [copied]);

  async function handleCopy() {
    setFailed(false);
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
    } catch {
      setFailed(true);
    }
  }

  return (
    <>
      <Button
        appearance="subtle"
        size="small"
        icon={copied ? <CheckmarkRegular /> : <CopyRegular />}
        onClick={() => void handleCopy()}
        disabled={disabled}
        aria-label={label}
      >
        {copied ? "Copied" : failed ? "Copy unavailable" : label}
      </Button>
      <span className="sr-only" role="status" aria-live="polite">
        {copied ? "Copied to clipboard" : failed ? "Copy failed" : ""}
      </span>
    </>
  );
}

export function KeyValue({
  label,
  children,
  className = "",
}: {
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={`key-value ${className}`}>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

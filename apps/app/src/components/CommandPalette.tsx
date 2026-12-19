import {
  Dialog,
  DialogBody,
  DialogSurface,
  Input,
} from "@fluentui/react-components";
import {
  ArrowSwapRegular,
  BeakerRegular,
  BoardRegular,
  DataBarVerticalRegular,
  DatabaseRegular,
  DocumentRegular,
  HistoryRegular,
  PlayCircleRegular,
  PlugConnectedRegular,
  SearchRegular,
  SettingsRegular,
} from "@fluentui/react-icons";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { useUiStore } from "../stores/ui";
import { Kbd } from "./ui";

interface CommandItem {
  id: string;
  label: string;
  hint: string;
  group: string;
  icon: ReactNode;
  keywords: string;
  perform: () => void;
}

export function CommandPalette() {
  const open = useUiStore((state) => state.paletteOpen);
  const setOpen = useUiStore((state) => state.setPaletteOpen);
  const theme = useUiStore((state) => state.theme);
  const setTheme = useUiStore((state) => state.setTheme);
  const toggleSidebar = useUiStore((state) => state.toggleSidebar);
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const activeRef = useRef<HTMLButtonElement>(null);

  const commands = useMemo<CommandItem[]>(() => {
    const go = (to: string) => () => {
      setOpen(false);
      navigate(to);
    };
    return [
      { id: "overview", label: "Overview", hint: "Recent runs, trends, provider status", group: "Go to", icon: <BoardRegular />, keywords: "home dashboard", perform: go("/") },
      { id: "datasets", label: "Datasets", hint: "Inventory, queries, corpus, validation", group: "Go to", icon: <DatabaseRegular />, keywords: "data corpus qrels", perform: go("/datasets") },
      { id: "providers", label: "Providers", hint: "Capabilities, requirements, limits, cost", group: "Go to", icon: <PlugConnectedRegular />, keywords: "retrieval copilot graph work iq", perform: go("/providers") },
      { id: "benchmarks", label: "Benchmarks", hint: "Build and run a new benchmark", group: "Go to", icon: <PlayCircleRegular />, keywords: "new run builder wizard", perform: go("/benchmarks") },
      { id: "runs", label: "Runs", hint: "All checkpointed benchmark runs", group: "Go to", icon: <HistoryRegular />, keywords: "history executions jobs", perform: go("/runs") },
      { id: "results", label: "Results", hint: "Open the latest completed results dashboard", group: "Go to", icon: <DataBarVerticalRegular />, keywords: "metrics dashboard charts", perform: go("/results") },
      { id: "compare", label: "Compare", hint: "Paired provider differences with bootstrap intervals", group: "Go to", icon: <ArrowSwapRegular />, keywords: "versus diff regression paired", perform: go("/compare") },
      { id: "lab", label: "Evaluation Lab", hint: "Deterministic answer-artifact evaluation", group: "Go to", icon: <BeakerRegular />, keywords: "groundedness citation judge answer artifact", perform: go("/lab") },
      { id: "reports", label: "Reports", hint: "Accessible HTML, Markdown, JSON, CSV exports", group: "Go to", icon: <DocumentRegular />, keywords: "export download html markdown", perform: go("/reports") },
      { id: "settings", label: "Settings", hint: "Theme, density, motion, workspace", group: "Go to", icon: <SettingsRegular />, keywords: "appearance preferences high contrast", perform: go("/settings") },
      {
        id: "toggle-theme",
        label: "Toggle light and dark appearance",
        hint: "Switch between Fluent light and dark themes",
        group: "Appearance",
        icon: <SettingsRegular />,
        keywords: "theme dark light contrast",
        perform: () => {
          setTheme(theme === "dark" ? "light" : "dark");
          setOpen(false);
        },
      },
      {
        id: "toggle-sidebar",
        label: "Collapse or expand the sidebar",
        hint: "More content width, or compact icon rails",
        group: "Workspace",
        icon: <BoardRegular />,
        keywords: "navigation rail width collapse expand",
        perform: () => {
          toggleSidebar();
          setOpen(false);
        },
      },
    ];
  }, [navigate, setOpen, setTheme, theme, toggleSidebar]);

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return commands;
    return commands.filter((command) =>
      `${command.label} ${command.hint} ${command.keywords} ${command.group}`.toLowerCase().includes(needle),
    );
  }, [commands, query]);

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setActiveIndex(0);
    const timer = window.setTimeout(() => inputRef.current?.focus(), 20);
    return () => window.clearTimeout(timer);
  }, [open]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  useEffect(() => {
    activeRef.current?.scrollIntoView({ block: "nearest" });
  }, [activeIndex]);

  function handleKeyDown(event: React.KeyboardEvent) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveIndex((index) => (filtered.length ? (index + 1) % filtered.length : 0));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex((index) => (filtered.length ? (index - 1 + filtered.length) % filtered.length : 0));
    } else if (event.key === "Enter") {
      event.preventDefault();
      const selected = filtered[activeIndex];
      if (selected) selected.perform();
    }
  }

  function handleOpenChange(_event: unknown, data: { open: boolean }) {
    setOpen(data.open);
  }

  let lastGroup = "";
  return (
    <Dialog open={open} onOpenChange={handleOpenChange} modalType="modal">
      <DialogSurface className="palette-surface" aria-label="Command palette">
        <DialogBody>
          <div className="palette-search">
            <SearchRegular aria-hidden />
            <Input
              ref={inputRef}
              appearance="underline"
              value={query}
              onChange={(_, data) => setQuery(data.value)}
              onKeyDown={handleKeyDown}
              placeholder="Type a page, task, or keyword…"
              aria-label="Search commands"
              aria-controls="command-palette-results"
              aria-activedescendant={
                filtered[activeIndex] ? `palette-option-${filtered[activeIndex].id}` : undefined
              }
              role="combobox"
              aria-expanded="true"
              aria-autocomplete="list"
              autoComplete="off"
              spellCheck={false}
            />
            <Kbd>Esc</Kbd>
          </div>
          <div
            className="palette-list"
            id="command-palette-results"
            role="listbox"
            aria-label="Available commands"
          >
            {filtered.length === 0 ? (
              <div className="state-block state-block-empty">
                <div>
                  <div className="state-title">No matching command</div>
                  <p className="state-message">Try “runs”, “compare”, “theme”, or “reports”.</p>
                </div>
              </div>
            ) : (
              filtered.map((command, index) => {
                const groupLabel = command.group !== lastGroup ? command.group : null;
                lastGroup = command.group;
                return (
                  <div key={command.id}>
                    {groupLabel ? (
                      <div className="palette-group-label" role="presentation">
                        {groupLabel}
                      </div>
                    ) : null}
                    <button
                      type="button"
                      id={`palette-option-${command.id}`}
                      role="option"
                      aria-selected={index === activeIndex}
                      className={`palette-item ${index === activeIndex ? "is-active" : ""}`}
                      ref={index === activeIndex ? activeRef : undefined}
                      onMouseMove={() => setActiveIndex(index)}
                      onClick={() => command.perform()}
                      tabIndex={-1}
                    >
                      <span className="nav-icon" aria-hidden>
                        {command.icon}
                      </span>
                      <span className="palette-item-copy">
                        <span className="palette-item-label">{command.label}</span>
                        <span className="palette-item-hint">{command.hint}</span>
                      </span>
                    </button>
                  </div>
                );
              })
            )}
          </div>
          <div className="palette-footer" aria-hidden>
            <span>
              <Kbd>↑</Kbd> <Kbd>↓</Kbd> navigate
            </span>
            <span>
              <Kbd>Enter</Kbd> open
            </span>
            <span>
              <Kbd>Esc</Kbd> close
            </span>
            <span>
              <Kbd>Ctrl</Kbd> <Kbd>K</Kbd> palette
            </span>
          </div>
        </DialogBody>
      </DialogSurface>
    </Dialog>
  );
}

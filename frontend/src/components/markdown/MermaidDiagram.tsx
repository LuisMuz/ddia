import { useCallback, useEffect, useId, useRef, useState } from "react";

import { useTheme, type Theme } from "../../lib/theme";
import { DiagramZoom } from "./DiagramZoom";

type State = { kind: "loading" } | { kind: "ready"; svg: string } | { kind: "error"; message: string };

/** Diagram palettes from the survey-chart tokens, so diagrams look native in both themes (docs/DESIGN.md). */
const PALETTES: Record<Theme, Record<string, string>> = {
  day: {
    background: "#EEF1EC",
    primaryColor: "#C9D6DE",
    primaryBorderColor: "#1D2B3A",
    primaryTextColor: "#1D2B3A",
    secondaryColor: "#E3E8E1",
    tertiaryColor: "#EEF1EC",
    lineColor: "#1D2B3A",
    textColor: "#1D2B3A",
    noteBkgColor: "#E3E8E1",
    noteBorderColor: "#8FA89A",
    actorBkg: "#C9D6DE",
    actorBorder: "#1D2B3A",
    signalColor: "#1D2B3A",
  },
  night: {
    background: "#142030",
    primaryColor: "#2C4257",
    primaryBorderColor: "#DCE3E8",
    primaryTextColor: "#DCE3E8",
    secondaryColor: "#1C2B3E",
    tertiaryColor: "#142030",
    lineColor: "#DCE3E8",
    textColor: "#DCE3E8",
    noteBkgColor: "#1C2B3E",
    noteBorderColor: "#6F8C7E",
    actorBkg: "#2C4257",
    actorBorder: "#DCE3E8",
    signalColor: "#DCE3E8",
  },
};

let initialisedFor: Theme | null = null;

async function renderDiagram(id: string, source: string, theme: Theme): Promise<string> {
  const { default: mermaid } = await import("mermaid");
  if (initialisedFor !== theme) {
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: "strict",
      theme: "base",
      darkMode: theme === "night",
      fontFamily: '"Archivo Variable", "Helvetica Neue", Arial, sans-serif',
      themeVariables: { ...PALETTES[theme], fontSize: "15px" },
    });
    initialisedFor = theme;
  }
  const { svg } = await mermaid.render(id, source);
  return svg;
}

/** The caption is the paragraph written just before the diagram ("## Diagram", caption, fence). */
function captionBefore(el: HTMLElement | null): string {
  const prev = el?.previousElementSibling;
  const text = prev?.tagName === "P" ? prev.textContent.trim() : "";
  return text || "Diagram";
}

/** A Mermaid diagram from a ```mermaid fence, rendered client-side on demand (the library loads lazily). */
export function MermaidDiagram({ source }: { source: string }) {
  const id = `mermaid-${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  const theme = useTheme();
  const [state, setState] = useState<State>({ kind: "loading" });
  const [zoomTitle, setZoomTitle] = useState<string | null>(null);
  const wrapper = useRef<HTMLDivElement>(null);
  const enlarge = useRef<HTMLButtonElement>(null);
  const closeZoom = useCallback(() => {
    setZoomTitle(null);
    enlarge.current?.focus(); // the dialog is unmounted, so return focus by hand
  }, []);

  useEffect(() => {
    let live = true;
    renderDiagram(id, source, theme).then(
      (svg) => {
        if (live) setState({ kind: "ready", svg });
      },
      (error: unknown) => {
        if (live)
          setState({ kind: "error", message: error instanceof Error ? error.message : String(error) });
      },
    );
    return () => {
      live = false;
    };
  }, [id, source, theme]);

  if (state.kind === "error") {
    return (
      <figure>
        <pre>
          <code>{source}</code>
        </pre>
        <figcaption className="mt-1 font-ui text-sm text-carmine-deep">
          This diagram could not be drawn: {state.message}
        </figcaption>
      </figure>
    );
  }
  return (
    <div ref={wrapper} className="relative">
      {state.kind === "ready" && (
        <button
          ref={enlarge}
          type="button"
          onClick={() => {
            setZoomTitle(captionBefore(wrapper.current));
          }}
          aria-haspopup="dialog"
          className="absolute top-2 right-2 z-10 flex items-center gap-1.5 rounded-sm border border-water-deep bg-paper px-2 py-1 font-ui text-xs font-semibold text-ink-soft hover:border-ink hover:text-ink"
        >
          <svg
            aria-hidden="true"
            viewBox="0 0 16 16"
            width="14"
            height="14"
            fill="none"
            stroke="currentColor"
          >
            <circle cx="7" cy="7" r="4.5" strokeWidth="1.5" />
            <path d="M10.5 10.5 14 14M5 7h4M7 5v4" strokeWidth="1.5" strokeLinecap="round" />
          </svg>
          Enlarge
        </button>
      )}
      <figure
        className="mermaid-figure overflow-x-auto rounded-md border border-water-deep bg-paper px-4 pt-10 pb-5"
        aria-busy={state.kind === "loading"}
      >
        {state.kind === "ready" ? (
          // Mermaid output with securityLevel "strict" is sanitised by Mermaid itself.
          <div className="flex justify-center" dangerouslySetInnerHTML={{ __html: state.svg }} />
        ) : (
          <p className="font-ui text-sm text-ink-soft">Drawing diagram…</p>
        )}
      </figure>
      {state.kind === "ready" && zoomTitle !== null && (
        // The copy gets its own ids so its internal references (markers, scoped styles) stay unique on the page.
        <DiagramZoom svg={state.svg.split(id).join(`${id}-zoom`)} title={zoomTitle} onClose={closeZoom} />
      )}
    </div>
  );
}

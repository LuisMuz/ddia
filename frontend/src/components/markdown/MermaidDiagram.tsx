import { useEffect, useId, useState } from "react";

type State = { kind: "loading" } | { kind: "ready"; svg: string } | { kind: "error"; message: string };

let initialised = false;

async function renderDiagram(id: string, source: string): Promise<string> {
  const { default: mermaid } = await import("mermaid");
  if (!initialised) {
    // Themed from the survey-chart tokens so diagrams look native (docs/DESIGN.md, Mermaid).
    mermaid.initialize({
      startOnLoad: false,
      securityLevel: "strict",
      theme: "base",
      fontFamily: '"Archivo Variable", "Helvetica Neue", Arial, sans-serif',
      themeVariables: {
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
        fontSize: "15px",
      },
    });
    initialised = true;
  }
  const { svg } = await mermaid.render(id, source);
  return svg;
}

/** A Mermaid diagram from a ```mermaid fence, rendered client-side on demand (the library loads lazily). */
export function MermaidDiagram({ source }: { source: string }) {
  const id = `mermaid-${useId().replace(/[^a-zA-Z0-9]/g, "")}`;
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let live = true;
    renderDiagram(id, source).then(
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
  }, [id, source]);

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
    <figure
      className="mermaid-figure overflow-x-auto rounded-md border border-water-deep bg-paper px-4 py-5"
      aria-busy={state.kind === "loading"}
    >
      {state.kind === "ready" ? (
        // Mermaid output with securityLevel "strict" is sanitised by Mermaid itself.
        <div className="flex justify-center" dangerouslySetInnerHTML={{ __html: state.svg }} />
      ) : (
        <p className="font-ui text-sm text-ink-soft">Drawing diagram…</p>
      )}
    </figure>
  );
}

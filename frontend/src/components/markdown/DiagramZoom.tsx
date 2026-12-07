import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

const MIN_SCALE = 0.25;
const MAX_SCALE = 4;
const MAX_FIT = 3; // small diagrams are enlarged to fit, but not beyond 3x
const STEP = 1.25;
const PAD = 32; // breathing room around the diagram when fitting, in px

interface Size {
  w: number;
  h: number;
}

/** The diagram's natural size, from its viewBox (Mermaid always sets one). */
function naturalSize(svg: SVGSVGElement): Size | null {
  const [, , w, h] =
    svg
      .getAttribute("viewBox")
      ?.trim()
      .split(/[\s,]+/)
      .map(Number) ?? [];
  return w !== undefined && h !== undefined && w > 0 && h > 0 ? { w, h } : null;
}

const clamp = (n: number) => Math.min(MAX_SCALE, Math.max(MIN_SCALE, n));

interface DiagramZoomProps {
  /** Mermaid SVG markup, with ids already made unique for this copy. */
  svg: string;
  /** What the diagram shows (its caption), used as the dialog title. */
  title: string;
  onClose: () => void;
}

/**
 * A diagram enlarged in a modal: fit to the screen first, then zoom with the buttons, the + / − / 0 keys or
 * Ctrl + scroll, and move around by dragging or scrolling. Escape closes it.
 */
export function DiagramZoom({ svg, title, onClose }: DiagramZoomProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const viewport = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLDivElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const [size, setSize] = useState<Size | null>(null);
  const [fit, setFit] = useState(1);
  const [scale, setScale] = useState(1);
  // Where the view was centred (as fractions of the content) before a zoom, so zooming keeps that spot in place.
  const anchor = useRef<{ x: number; y: number } | null>(null);

  useEffect(() => {
    const el = dialog.current;
    if (!el) return;
    if (typeof el.showModal === "function") el.showModal();
    else el.setAttribute("open", ""); // jsdom has no showModal
    // Start keyboard users on Close, so Escape, Tab and the zoom keys all work straight away.
    closeButton.current?.focus();
    const closed = () => {
      onClose();
    };
    el.addEventListener("close", closed);
    return () => {
      el.removeEventListener("close", closed);
    };
  }, [onClose]);

  // Measure once, then start at "fit to screen".
  useLayoutEffect(() => {
    const el = canvas.current?.querySelector("svg");
    const vp = viewport.current;
    if (!el || !vp) return;
    const natural = naturalSize(el);
    if (!natural) return;
    el.removeAttribute("style"); // drops Mermaid's max-width, which would cap the zoom
    const available = { w: vp.clientWidth - PAD, h: vp.clientHeight - PAD };
    const fitted =
      available.w > 0 && available.h > 0
        ? Math.min(MAX_FIT, available.w / natural.w, available.h / natural.h)
        : 1;
    setSize(natural);
    setFit(clamp(fitted));
    setScale(clamp(fitted));
  }, [svg]);

  // Apply the scale to the SVG, then restore the centre point recorded before the zoom.
  useLayoutEffect(() => {
    const el = canvas.current?.querySelector("svg");
    const vp = viewport.current;
    if (!el || !size || !vp) return;
    el.setAttribute("width", String(Math.round(size.w * scale)));
    el.setAttribute("height", String(Math.round(size.h * scale)));
    if (anchor.current) {
      vp.scrollLeft = anchor.current.x * vp.scrollWidth - vp.clientWidth / 2;
      vp.scrollTop = anchor.current.y * vp.scrollHeight - vp.clientHeight / 2;
      anchor.current = null;
    }
  }, [scale, size]);

  const zoomTo = useCallback((next: number) => {
    const vp = viewport.current;
    if (vp && vp.scrollWidth > 0 && vp.scrollHeight > 0) {
      anchor.current = {
        x: (vp.scrollLeft + vp.clientWidth / 2) / vp.scrollWidth,
        y: (vp.scrollTop + vp.clientHeight / 2) / vp.scrollHeight,
      };
    }
    setScale(clamp(next));
  }, []);

  // Ctrl/⌘ + wheel (and trackpad pinch, which browsers report the same way) zooms; plain scrolling pans.
  // Registered natively because React's wheel listener is passive and cannot stop the page from zooming.
  useEffect(() => {
    const vp = viewport.current;
    if (!vp) return;
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      setScale((s) => clamp(e.deltaY < 0 ? s * 1.1 : s / 1.1));
    };
    vp.addEventListener("wheel", onWheel, { passive: false });
    return () => {
      vp.removeEventListener("wheel", onWheel);
    };
  }, []);

  // Drag to pan with a mouse; touch and pens scroll natively.
  const drag = useRef<{ x: number; y: number; left: number; top: number } | null>(null);
  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.pointerType !== "mouse" || e.button !== 0) return;
    const vp = e.currentTarget;
    drag.current = { x: e.clientX, y: e.clientY, left: vp.scrollLeft, top: vp.scrollTop };
    vp.setPointerCapture(e.pointerId);
  };
  const onPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const start = drag.current;
    if (!start) return;
    e.currentTarget.scrollLeft = start.left - (e.clientX - start.x);
    e.currentTarget.scrollTop = start.top - (e.clientY - start.y);
  };
  const endDrag = () => {
    drag.current = null;
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLDialogElement>) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "+" || e.key === "=") zoomTo(scale * STEP);
    else if (e.key === "-" || e.key === "_") zoomTo(scale / STEP);
    else if (e.key === "0") zoomTo(fit);
    else return;
    e.preventDefault();
  };

  // Closing fires the dialog's "close" event, which calls onClose; without dialog support (jsdom), call it directly.
  const close = () => {
    if (typeof dialog.current?.close === "function") dialog.current.close();
    else onClose();
  };

  const control =
    "rounded-md border border-ink px-3 py-1.5 text-sm font-semibold hover:bg-ink hover:text-paper disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-ink";

  return createPortal(
    <dialog
      ref={dialog}
      aria-labelledby="diagram-zoom-title"
      onKeyDown={onKeyDown}
      className="diagram-zoom fixed inset-0 m-auto flex h-[calc(100dvh-2rem)] max-h-none w-[calc(100vw-2rem)] max-w-none flex-col overflow-hidden rounded-md border border-ink bg-paper p-0 text-ink backdrop:bg-ink/60"
    >
      <header className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-water-deep px-4 py-3">
        <h2 id="diagram-zoom-title" className="min-w-0 flex-1 text-base font-semibold">
          {title}
        </h2>
        <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Zoom">
          <button
            type="button"
            className={control}
            onClick={() => {
              zoomTo(scale / STEP);
            }}
            disabled={scale <= MIN_SCALE}
          >
            Zoom out
          </button>
          <output aria-live="polite" className="w-14 text-center text-sm tabular-nums">
            {Math.round(scale * 100)}%
          </output>
          <button
            type="button"
            className={control}
            onClick={() => {
              zoomTo(scale * STEP);
            }}
            disabled={scale >= MAX_SCALE}
          >
            Zoom in
          </button>
          <button
            type="button"
            className={control}
            onClick={() => {
              zoomTo(fit);
            }}
          >
            Fit to screen
          </button>
          <button type="button" className={control} onClick={close} ref={closeButton}>
            Close
          </button>
        </div>
      </header>
      <div
        ref={viewport}
        className="min-h-0 flex-1 cursor-grab overflow-auto active:cursor-grabbing"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={endDrag}
        onPointerCancel={endDrag}
      >
        <div ref={canvas} className="grid min-h-full w-max min-w-full place-items-center p-4">
          {/* Mermaid output with securityLevel "strict" is sanitised by Mermaid itself. */}
          <div dangerouslySetInnerHTML={{ __html: svg }} />
        </div>
      </div>
      <p className="border-t border-water-deep px-4 py-2 text-xs text-ink-soft">
        Drag or scroll to move around. Zoom with the buttons, the + and − keys, or Ctrl and scroll. Press 0 to
        fit, Escape to close.
      </p>
    </dialog>,
    document.body,
  );
}

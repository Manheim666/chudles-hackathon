"use client";
import { useLayoutEffect, useRef, type HTMLAttributes } from "react";

type Props = HTMLAttributes<HTMLDivElement> & {
  /** Changes whenever the selected item changes; triggers a re-measure. */
  active: unknown;
  /** "pill" fills the active item's box; "line" draws a 2px underline under it. */
  variant?: "pill" | "line";
};

/**
 * A group of tabs/links with one indicator that glides to the active item.
 * Mark the active child with `data-glide-on` (e.g. `data-glide-on={on || undefined}`).
 * The indicator is positioned straight on the DOM, so moving it causes no re-render.
 */
export function Glide({ active, variant = "pill", className = "", children, ...rest }: Props) {
  const group = useRef<HTMLDivElement>(null);
  const pill = useRef<HTMLSpanElement>(null);

  useLayoutEffect(() => {
    const box = group.current;
    const p = pill.current;
    if (!box || !p) return;
    const place = () => {
      const a = box.querySelector<HTMLElement>(":scope > [data-glide-on]");
      if (!a) { p.style.opacity = "0"; return; }
      p.style.opacity = "1";
      p.style.width = `${a.offsetWidth}px`;
      if (variant === "line") {
        p.style.transform = `translateX(${a.offsetLeft}px)`;
      } else {
        p.style.height = `${a.offsetHeight}px`;
        p.style.transform = `translate(${a.offsetLeft}px, ${a.offsetTop}px)`;
      }
      // The first placement jumps into position; transitions start after it.
      if (!p.dataset.ready) requestAnimationFrame(() => { p.dataset.ready = "1"; });
    };
    place();
    // Re-measure when the group or an item resizes (wrapping, bold active label, fonts loading).
    const ro = new ResizeObserver(place);
    ro.observe(box);
    for (const c of Array.from(box.children)) ro.observe(c);
    return () => ro.disconnect();
  }, [active, variant]);

  return (
    <div ref={group} className={`glide-group glide-${variant} ${className}`} {...rest}>
      <span ref={pill} className="glide" aria-hidden="true" />
      {children}
    </div>
  );
}

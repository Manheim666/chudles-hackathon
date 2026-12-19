"use client";
import { useLayoutEffect, useRef, type HTMLAttributes } from "react";

type Props = HTMLAttributes<HTMLDivElement> & {
  active: unknown;
  variant?: "pill" | "line";
};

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
      if (!p.dataset.ready) requestAnimationFrame(() => { p.dataset.ready = "1"; });
    };
    place();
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

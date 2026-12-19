"use client";
import { useSyncExternalStore } from "react";
import { fmtLongDate } from "@/lib/api";

const noop = () => () => {};

/** Today's date, rendered only in the browser (the server has no "today" for the visitor). */
export function Today() {
  const text = useSyncExternalStore(noop, () => fmtLongDate(new Date()), () => "");
  return <>{text}</>;
}

"use client";
import { useSyncExternalStore } from "react";
import { fmtLongDate } from "@/lib/api";

const noop = () => () => {};

export function Today() {
  const text = useSyncExternalStore(noop, () => fmtLongDate(new Date()), () => "");
  return <>{text}</>;
}

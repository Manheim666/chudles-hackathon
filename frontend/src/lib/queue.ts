type Queued = { deadline: string | null; decision?: { confidence: number } | null };

const confidence = (d: Queued) => d.decision?.confidence ?? 0;

export const byDeadlineThenConfidence = (a: Queued, b: Queued) =>
  (a.deadline ?? "9999").localeCompare(b.deadline ?? "9999") || confidence(a) - confidence(b);

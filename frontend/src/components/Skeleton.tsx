import type { CSSProperties } from "react";

/** One shimmering placeholder bar. */
export function Sk({ w = "100%", h = 12, r, style }: { w?: number | string; h?: number; r?: number; style?: CSSProperties }) {
  return <span className="sk" style={{ width: w, height: h, borderRadius: r, ...style }} />;
}

/** Invisible for the first ~120 ms, so fast local responses skip the placeholder. */
function SkWrap({ children, label = "Yüklənir…" }: { children: React.ReactNode; label?: string }) {
  return (
    <div className="sk-wrap" role="status" aria-busy="true">
      <span className="sr-only">{label}</span>
      {children}
    </div>
  );
}

const WIDTHS = [62, 48, 70, 55];

export function ListSkeleton() {
  return (
    <SkWrap label="Sənədlər yüklənir…">
      <div className="table-wrap">
        <table className="tbl" aria-hidden="true">
          <tbody>
            {WIDTHS.map((w, i) => (
              <tr key={i}>
                <td style={{ width: 92 }}><Sk w={60} h={12} /></td>
                <td><Sk w={`${w}%`} h={14} /><Sk w={`${w - 25}%`} h={11} style={{ marginTop: 8 }} /></td>
                <td style={{ width: "20%" }}><Sk w="70%" h={12} /></td>
                <td style={{ width: 120 }}><Sk w={76} h={12} /></td>
                <td style={{ width: 170 }}><Sk w={110} h={12} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </SkWrap>
  );
}

export function DocSkeleton() {
  return (
    <SkWrap label="Sənəd yüklənir…">
      <div className="docpage" aria-hidden="true">
        <div className="doc-head">
          <Sk w={220} h={12} />
          <Sk w="55%" h={26} />
          <Sk w="40%" h={14} />
        </div>
        <div className="docgrid">
          <div className="paper" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
            {[90, 100, 96, 70, 0, 100, 88, 60].map((w, i) => w ? <Sk key={i} w={`${w}%`} h={13} /> : <span key={i} style={{ height: 8 }} />)}
          </div>
          <div className="card decide">
            <Sk w="45%" h={16} />
            {[0, 1].map((i) => <Sk key={i} h={46} r={10} />)}
            <Sk h={110} r={10} />
            <Sk h={44} r={10} />
          </div>
        </div>
      </div>
    </SkWrap>
  );
}

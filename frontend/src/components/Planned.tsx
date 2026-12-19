import Link from "next/link";

export function Planned({ title, text }: { title: string; text: string }) {
  return (
    <div className="page">
      <h1 className="h1">{title}</h1>
      <div className="card placeholder">
        <p style={{ margin: "0 0 8px" }}>{text}</p>
        <p className="muted" style={{ margin: "0 0 18px", fontSize: 14 }}>Bu ekran növbəti mərhələdə hazırlanacaq.</p>
        <Link href="/" className="btn">Gələn sənədlərə qayıt</Link>
      </div>
    </div>
  );
}

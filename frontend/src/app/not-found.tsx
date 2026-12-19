import Link from "next/link";
import { Icon } from "@/components/Icon";

export default function NotFound() {
  return (
    <div className="page">
      <div className="card empty">
        <span className="empty-icon"><Icon name="search" size={22} /></span>
        <strong>Səhifə tapılmadı</strong>
        <span>Ünvan səhv yazılıb və ya səhifə silinib.</span>
        <Link href="/" className="btn btn-primary">Gələn sənədlərə qayıt</Link>
      </div>
    </div>
  );
}

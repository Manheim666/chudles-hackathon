"use client";
import { useState } from "react";
import { Icon } from "@/components/Icon";
import { StudentRequests } from "@/components/StudentRequests";
import { ChatWidget } from "@/components/ChatWidget";
import type { Person } from "@/lib/student";

// Prototype of the university LMS (SEMS) with the new "Ərizələr" section, to show where the
// student request page lives. Only "Ərizələr" works; the other sections are static copies of
// the current LMS screen. The profile is a fictional demo student.

const PROFILE: Person & { patronymic: string; level: string; year: string; major: string } = {
  name: "Məmmədova Aysel",
  patronymic: "Rauf qızı",
  studentId: "BDU-23-01457",
  faculty: "Tətbiqi riyaziyyat və kibernetika",
  course: "4",
  contact: "aysel@example.com",
  level: "Bakalavriat",
  year: "2023",
  major: "Kompüter elmləri",
};

type Tab = "tedris" | "imtahan" | "hesabatlar" | "erizeler";

// Small line icons the shared Icon set does not have.
const svg = (d: React.ReactNode, size = 20) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
);
const I = {
  book: svg(<><path d="M3 5.5C5.5 4 8.5 4 12 6c3.5-2 6.5-2 9-.5V19c-2.5-1.5-5.5-1.5-9 .5-3.5-2-6.5-2-9-.5z" /><path d="M12 6v13.5M6 9h3M6 12h3" /></>),
  exam: svg(<><rect x="3" y="3" width="8" height="8" rx="2" fill="currentColor" /><rect x="13" y="3" width="8" height="8" rx="2" /><rect x="3" y="13" width="8" height="8" rx="2" /><rect x="13" y="13" width="8" height="8" rx="2" fill="currentColor" /></>),
  report: svg(<><rect x="3" y="7" width="18" height="13" rx="3" /><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" /><circle cx="12" cy="13.5" r="2.5" /></>),
  forms: svg(<><path d="M7 3h7l5 5v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z" /><path d="M14 3v5h5M9 13h6M9 17h4" /></>),
  panel: svg(<><rect x="3" y="3" width="18" height="18" rx="5" /><path d="M10 3v18" /></>, 22),
  bell: svg(<><path d="M6 9a6 6 0 0 1 12 0c0 6 2 7.5 2 7.5H4S6 15 6 9" /><path d="M10 20a2 2 0 0 0 4 0" /></>, 22),
  user: svg(<><circle cx="12" cy="8" r="4" /><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" /></>, 22),
  folder: svg(<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" fill="currentColor" stroke="none" />, 24),
  filter: svg(<path d="M4 6h16M7 12h10M10 18h4" />),
  star: svg(<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.2l1-6.2L3 9.6l6.2-.9z" />, 22),
  search: svg(<><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></>),
};

const NAV: { id: Tab; label: string; icon: React.ReactNode; more?: boolean }[] = [
  { id: "tedris", label: "Tədris", icon: I.book, more: true },
  { id: "imtahan", label: "İmtahan", icon: I.exam },
  { id: "hesabatlar", label: "Hesabatlar", icon: I.report },
  { id: "erizeler", label: "Ərizələr", icon: I.forms },
];

export default function LmsPrototype() {
  const [tab, setTab] = useState<Tab>("hesabatlar");
  // Bumped on every nav click: a new key remounts the request form, so "Ərizələr" always opens the template list.
  const [visit, setVisit] = useState(0);
  const initials = PROFILE.name.split(" ").map((w) => w[0]).join("");

  return (
    <div className="lms">
      <aside className="lms-side">
        <div className="lms-logo" role="img" aria-label="Bakı Dövlət Universiteti" />
        <span className="lms-collapse" aria-hidden="true">{I.panel}</span>

        <section className="lms-profile">
          <div className="lms-cover" />
          <div className="lms-avatar">{initials}</div>
          <h2>{PROFILE.name} {PROFILE.patronymic}</h2>
          <dl>
            <div><dt>Təhsil səviyyəsi:</dt> <dd>{PROFILE.level}</dd></div>
            <div><dt>Qəbul ili:</dt> <dd>{PROFILE.year}</dd></div>
            <div><dt>Fakültə:</dt> <dd>{PROFILE.faculty}</dd></div>
            <div><dt>İxtisas:</dt> <dd>{PROFILE.major}</dd></div>
          </dl>
        </section>

        <nav className="lms-nav" aria-label="İstifadəçi paneli">
          <div className="lms-nav-label">İstifadəçi paneli</div>
          {NAV.map((n) => (
            <button key={n.id} className={tab === n.id ? "on" : ""} aria-current={tab === n.id ? "page" : undefined} onClick={() => { setTab(n.id); setVisit((x) => x + 1); }}>
              <span className="lms-nav-icon">{n.icon}</span>
              <span>{n.label}</span>
              {n.more && <span className="lms-more"><Icon name="chevron" size={18} /></span>}
              {n.id === "erizeler" && <span className="lms-new">Yeni</span>}
            </button>
          ))}
        </nav>
      </aside>

      <div className="lms-main">
        <header className="lms-top">
          <span className="lms-title">SEMS - Tədrisin və Elmi fəaliyyətin idarə olunması sistemi</span>
          <span className="lms-lang">Az <Icon name="chevron" size={14} /></span>
          <span className="lms-round">{I.bell}</span>
          <span className="lms-round">{I.user}</span>
        </header>

        {/* Only this area scrolls, so content never slides under the top bar. */}
        <div className="lms-body">
        {tab === "erizeler" ? (
          <StudentRequests key={visit} profile={PROFILE} />
        ) : tab === "hesabatlar" ? (
          <>
            <div className="lms-bar">
              <span className="lms-folder">{I.folder}</span>
              <b>Hesabat sayı: 1</b>
              <label className="lms-search"><input placeholder="Axtarış et" aria-label="Axtarış et" />{I.search}</label>
              <button className="lms-btn">{I.filter}Filtr et</button>
            </div>
            <div className="lms-row">
              <div>
                <b>Tələbə transkripti</b>
                <span>Tələbə</span>
              </div>
              <button className="lms-btn">Ətraflı bax</button>
              <span className="lms-star">{I.star}</span>
            </div>
          </>
        ) : (
          <div className="lms-empty">Bu bölmə prototipdə göstərilmir. Yeni bölmə: <button onClick={() => setTab("erizeler")}>Ərizələr</button></div>
        )}
        </div>
      </div>
      {tab === "erizeler" && <ChatWidget />}
    </div>
  );
}

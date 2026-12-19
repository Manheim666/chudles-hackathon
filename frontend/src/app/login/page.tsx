"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { LogoMark } from "@/components/Logo";
import { api, type Department } from "@/lib/api";
import { checkCredentials, ROLES, saveSession, type Credentials, type LoginErrors, type Role } from "@/lib/session";
import { CENTRAL_OFFICE, FACULTIES } from "@/lib/units";

export default function LoginPage() {
  const router = useRouter();
  const [s, setS] = useState<Credentials>({ name: "", role: "clerk", unit: "", password: "" });
  const [errors, setErrors] = useState<LoginErrors>({});
  const [departments, setDepartments] = useState<Department[] | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);

  useEffect(() => {
    api.departments().then((d) => setDepartments(d.filter((x) => x.is_active))).catch(() => setLoadFailed(true));
  }, []);

  const pickRole = (role: Role) => setS({ ...s, role, unit: "" });

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const errs = checkCredentials(s);
    setErrors(errs);
    if (Object.keys(errs).length) return;
    saveSession({ name: s.name, role: s.role, unit: s.unit });
    router.replace("/");
  };

  const hint = ROLES.find((r) => r.id === s.role)?.hint;
  const deptOptions = (departments ?? []).map((d) => <option key={d.id} value={d.name}>{d.name}</option>);

  return (
    <div className="st-wrap login-wrap">
      <header className="st-top">
        <span className="st-badge"><LogoMark size={36} /></span>
        <div>
          <b>Sənəd Yönləndir</b>
          <span>Bakı Dövlət Universiteti</span>
        </div>
      </header>

      <form className="card st-card" onSubmit={submit} noValidate>
        <div>
          <h1 className="h1">Sistemə giriş</h1>
          <p className="lead">Kim olduğunuzu və hansı bölmədə işlədiyinizi seçin. Siyahı və imkanlar buna görə qurulur.</p>
        </div>

        <fieldset className="st-set">
          <legend className="label">Rol</legend>
          <div className="role-pick" role="radiogroup" aria-label="Rol">
            {ROLES.map((r) => (
              <button key={r.id} type="button" role="radio" aria-checked={s.role === r.id} className={s.role === r.id ? "on" : ""} onClick={() => pickRole(r.id)}>
                {r.label}
              </button>
            ))}
          </div>
          {hint && <p className="muted role-hint">{hint}</p>}
        </fieldset>

        <fieldset className="st-set">
          <legend className="label">Məlumatlar</legend>
          <div className="st-grid">
            <label className="st-field st-wide">Ad, soyad
              <input className="st-inp" value={s.name} onChange={(e) => setS({ ...s, name: e.target.value })} autoComplete="name" aria-invalid={!!errors.name} />
              {errors.name && <span className="st-err">{errors.name}</span>}
            </label>

            <label className="st-field st-wide">Şifrə
              <input className="st-inp" type="password" value={s.password} onChange={(e) => setS({ ...s, password: e.target.value })} autoComplete="current-password" aria-invalid={!!errors.password} />
              {errors.password && <span className="st-err">{errors.password}</span>}
            </label>

            {s.role === "clerk" && (
              <label className="st-field st-wide">Fakültə və ya şöbə
                <select className="st-inp" value={s.unit} onChange={(e) => setS({ ...s, unit: e.target.value })} aria-invalid={!!errors.unit}>
                  <option value="">Seçin</option>
                  <option value={CENTRAL_OFFICE}>{CENTRAL_OFFICE} (mərkəzi kargüzarlıq)</option>
                  <optgroup label="Fakültələr">
                    {FACULTIES.map((f) => <option key={f} value={`${f} fakültəsi`}>{f}</option>)}
                  </optgroup>
                  {deptOptions.length > 0 && <optgroup label="Şöbələr">{deptOptions}</optgroup>}
                </select>
                {errors.unit && <span className="st-err">{errors.unit}</span>}
              </label>
            )}

            {s.role === "department" && (
              <label className="st-field st-wide">Şöbə
                <select className="st-inp" value={s.unit} onChange={(e) => setS({ ...s, unit: e.target.value })} aria-invalid={!!errors.unit} disabled={!departments}>
                  <option value="">{departments ? "Seçin" : loadFailed ? "Şöbələr yüklənmədi" : "Yüklənir…"}</option>
                  {deptOptions}
                </select>
                {errors.unit && <span className="st-err">{errors.unit}</span>}
              </label>
            )}
          </div>
          {loadFailed && <div className="warn-box">Şöbələrin siyahısı serverdən gəlmədi. Server işə düşəndən sonra səhifəni yeniləyin.</div>}
        </fieldset>

        <button className="btn btn-primary btn-block" type="submit">Daxil ol</button>
      </form>
    </div>
  );
}

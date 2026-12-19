"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { LogoMark } from "@/components/Logo";
import { api } from "@/lib/api";
import { saveSession } from "@/lib/session";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password) {
      setError("İstifadəçi adını və şifrəni yazın");
      return;
    }
    setBusy(true);
    try {
      saveSession(await api.login(username, password));
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error && err.message !== "Failed to fetch" ? err.message : "Serverə qoşulmaq olmadı");
      setBusy(false);
    }
  };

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
          <p className="lead">İstifadəçi adınızı və şifrənizi yazın. Rolunuz və bölməniz hesabınıza görə müəyyən olunur.</p>
        </div>

        <label className="st-field">İstifadəçi adı
          <input className="st-inp" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" autoCapitalize="none" spellCheck={false} aria-invalid={!!error} />
        </label>
        <label className="st-field">Şifrə
          <input className="st-inp" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" aria-invalid={!!error} />
        </label>
        {error && <span className="st-err" role="alert">{error}</span>}

        <button className="btn btn-primary btn-block" type="submit" disabled={busy}>Daxil ol</button>
      </form>
    </div>
  );
}

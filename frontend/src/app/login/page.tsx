"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { LogoMark } from "@/components/Logo";
import { login, saveSession } from "@/lib/session";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password) {
      setError("İstifadəçi adını və şifrəni yazın");
      return;
    }
    const session = login(username, password);
    if (!session) {
      setError("İstifadəçi adı və ya şifrə yanlışdır");
      return;
    }
    saveSession(session);
    router.replace("/");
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

        <button className="btn btn-primary btn-block" type="submit">Daxil ol</button>
      </form>
    </div>
  );
}

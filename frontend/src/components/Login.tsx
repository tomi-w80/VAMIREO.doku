import { useState, type FormEvent } from "react";
import { api, ApiError, type Me } from "../api";
import { BrandHeader } from "./Brand";
import { LegalLinks } from "./Imprint";
import { MeaningFigure } from "./Meaning";

type Props = { notice: string | null; onLoggedIn: (me: Me) => void };

export function Login({ notice, onLoggedIn }: Props) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const me = await api<Me>("/auth/login", {
        method: "POST",
        body: { username, password },
        skipAuthRedirect: true,
      });
      setPassword("");
      onLoggedIn(me);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Anmeldung fehlgeschlagen.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <BrandHeader />
      <main className="app-main login-page">
        {/* Grafik links nur auf breiten Bildschirmen; mobil nur die Anmeldung */}
        <MeaningFigure className="login-art" loading="eager" />
        <div className="login-panel">
          <form
            className="card"
            onSubmit={submit}
            aria-labelledby="login-title"
          >
            <h2 id="login-title">Anmelden</h2>
            {notice && (
              <p className="info" role="status">
                {notice}
              </p>
            )}
            <label htmlFor="username">Benutzername</label>
            <input
              id="username"
              autoComplete="username"
              autoCapitalize="none"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
            <label htmlFor="password">Passwort</label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            <button type="submit" className="primary" disabled={busy}>
              {busy ? "Anmeldung läuft …" : "Anmelden"}
            </button>
          </form>
          <p className="login-footer">
            <LegalLinks withHandbook className="legal-links" />
          </p>
        </div>
      </main>
    </>
  );
}

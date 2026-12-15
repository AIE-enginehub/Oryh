import { useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link, useOutletContext } from "react-router-dom";
import type { ConsoleContext } from "../App";
import { ApiError, changePassword } from "../api/client";
import { useI18n } from "../i18n";

export function PasswordPage() {
  const { t } = useI18n();
  const { bootstrap } = useOutletContext<ConsoleContext>();
  const cache = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    const current = String(data.get("current"));
    const next = String(data.get("next"));
    if (next !== data.get("confirm")) return setError(t("passwordMismatch"));
    if (current === next) return setError(t("passwordSame"));
    setError("");
    setBusy(true);
    try {
      // Avoid retaining either password in the mutation cache.
      await changePassword({ current_password: current, new_password: next });
      form.reset();
      setSaved(true);
      await cache.invalidateQueries({ queryKey: ["console", "bootstrap"] });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        await cache.invalidateQueries({ queryKey: ["console", "bootstrap"] });
      }
      setError(err instanceof ApiError && err.status === 400
        ? t("wrongPassword") : err instanceof ApiError && err.status === 429
          ? t("passwordThrottled") : t("passwordChangeFailed"));
    } finally {
      setBusy(false);
    }
  }

  return <section className="data-panel password-panel">
    <h2>{t("changePassword")}</h2>
    {saved ? <>
      <p role="status">{t("passwordChanged")}</p>
      <Link className="button primary" to="/dashboard">{t("returnDashboard")}</Link>
    </> : <form onSubmit={submit}>
      <p>{t("passwordHint")}</p>
      <input type="hidden" name="username" autoComplete="username" value={bootstrap.user.email} />
      {(["current", "next", "confirm"] as const).map((name) => (
        <div className="field" key={name}>
          <label htmlFor={name}>{t(name === "current" ? "currentPassword" : name === "next" ? "newPassword" : "confirmPassword")}</label>
          <input id={name} name={name} type="password" required minLength={name === "current" ? 1 : 8}
            maxLength={200} autoComplete={name === "current" ? "current-password" : "new-password"} />
        </div>
      ))}
      {error && <div className="form-error" role="alert">{error}</div>}
      <button className="button primary" disabled={busy} type="submit">{t("changePassword")}</button>
    </form>}
  </section>;
}

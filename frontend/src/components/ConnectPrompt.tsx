import { useQuery } from "@tanstack/react-query";
import { Copy } from "@phosphor-icons/react";
import { useRef, useState } from "react";

import { useI18n } from "../i18n";

export function ConnectPrompt() {
  const { t, language } = useI18n();
  const lang = language === "en" ? "en" : "zh";
  const [result, setResult] = useState<"copied" | "manual">();
  const preview = useRef<HTMLParagraphElement>(null);
  const { data: prompt } = useQuery({
    queryKey: ["connect-prompt", lang],
    queryFn: async () => {
      const response = await fetch(`/web/connect/prompt?lang=${lang}`, {
        credentials: "omit", redirect: "error",
      });
      if (!response.ok || !response.headers.get("content-type")?.startsWith("text/plain")) {
        throw new Error("Connection prompt unavailable");
      }
      return response.text();
    },
    retry: false,
    staleTime: Infinity,
  });

  const copy = async () => {
    if (!prompt) return;
    try {
      await navigator.clipboard.writeText(prompt);
      setResult("copied");
    } catch {
      if (preview.current) window.getSelection()?.selectAllChildren(preview.current);
      setResult("manual");
    }
  };

  const guide = `/web/connect?lang=${lang}`;
  return (
    <div className="trial-connect">
      <strong>{t("connectAgent")}</strong>
      {prompt && <p ref={preview}>{prompt}</p>}
      <div className="trial-actions">
        {prompt ? (
          <button className="button primary" type="button" onClick={copy}>
            <Copy size={16} aria-hidden />{t("copyConnection")}
          </button>
        ) : <a className="button primary" href={guide}>{t("connectAgentGuide")}</a>}
        <a className="workspace-text-link" href={guide + "#manual"}>{t("manualInstall")}</a>
        <span role="status">{result && t(result === "copied" ? "connectionCopied" : "copyManually")}</span>
      </div>
    </div>
  );
}

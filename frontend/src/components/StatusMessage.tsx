interface StatusMessageProps {
  tone: "success" | "error" | "info";
  text: string;
}

export function StatusMessage({ tone, text }: StatusMessageProps) {
  return (
    <div
      className={`status-message ${tone}`}
      role={tone === "error" ? "alert" : "status"}
    >
      {text}
    </div>
  );
}

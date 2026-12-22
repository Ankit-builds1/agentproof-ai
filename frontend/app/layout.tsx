import "@fontsource-variable/manrope";
import "@fontsource-variable/jetbrains-mono";
import "./globals.css";
import "./runs.css";
import { Shell } from "../components/shell";
import { isDemo } from "../lib/mode";

export const metadata = { title: isDemo ? "AgentProof AI · Read-only demo" : "AgentProof AI · Local workspace" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><Shell>{children}</Shell></body></html>;
}

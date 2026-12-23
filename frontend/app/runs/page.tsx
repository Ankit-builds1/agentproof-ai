import { Explorer } from "../../components/explorer";
import { isDemo } from "../../lib/mode";

export const metadata = { title: (isDemo ? "Run history" : "Runs explorer") + " · AgentProof AI" };

export default function Page() {
  return <Explorer/>;
}

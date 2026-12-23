import { isStatic } from "../../lib/mode";
import { ConnectionPanel } from "../../components/workspace";

export const metadata = { title: (isStatic ? "Site status" : "Connection") + " · AgentProof AI" };

export default function Page() {
  return <ConnectionPanel />;
}

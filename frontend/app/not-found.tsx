import Link from "next/link";
import { ArrowRight } from "lucide-react";

export const metadata = { title: "Page not found · AgentProof AI" };

export default function NotFound() {
  return <div className="panel notice">
    <h1>Page not found</h1><p>This address does not match a page or a recorded run.</p>
    <Link className="btn" href="/">Back to overview<ArrowRight size={16}/></Link>
  </div>;
}

import { readFileSync } from "node:fs";
import { notFound } from "next/navigation";
import { Details } from "../../../components/details";
import { isStatic } from "../../../lib/mode";
import { validId } from "../../../lib/runs";

export const metadata = { title: "Run details · AgentProof AI" };

// The static site needs one page per recorded run. Servers keep reading runs on request.
export const generateStaticParams = isStatic ? () =>
  (JSON.parse(readFileSync("recorded/runs.json","utf8")).items as {id:string}[]).map(({id}) => ({id})) : undefined;

export default async function Page({params}:{params:Promise<{id:string}>}) {
  const {id} = await params;
  if (!validId(id)) notFound();
  return <Details key={id} id={id.toLowerCase()}/>;
}

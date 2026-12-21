import { notFound } from "next/navigation";
import { Details } from "../../../components/details";
import { validId } from "../../../lib/runs";

export const metadata = { title: "Run details · AgentProof AI" };

export default async function Page({params}:{params:Promise<{id:string}>}) {
  const {id} = await params;
  if (!validId(id)) notFound();
  return <Details key={id} id={id.toLowerCase()}/>;
}

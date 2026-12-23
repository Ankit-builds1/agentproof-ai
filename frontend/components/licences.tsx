import { ArrowUpRight, FileText, Package, Scale } from "lucide-react";
import { delivered } from "../lib/licences";
import metadata from "../package.json";

const texts:Record<string,string> = {
  "0BSD":"https://spdx.org/licenses/0BSD.html",
  "Apache-2.0":"https://www.apache.org/licenses/LICENSE-2.0",
  "ISC and MIT":"https://spdx.org/licenses/ISC.html",
  "MIT":"https://spdx.org/licenses/MIT.html",
  "OFL-1.1":"https://openfontlicense.org/open-font-license-official-text/",
};

function Out({href,children}:{href:string;children:React.ReactNode}) {
  return <a className="inner-link" href={href} target="_blank" rel="noopener noreferrer">{children}<ArrowUpRight size={14}/></a>;
}

export function Licences() {
  const groups = Object.entries(delivered);
  const count = groups.reduce((n,[,items])=>n+items.length,0);
  return <>
    <div className="title"><h1>Licences and notices</h1>
      <p>The licence for AgentProof AI and the third-party work in the files your browser downloads.</p></div>
    <div className="rp-grid">
      <section className="panel">
        <h2 className="panel-title"><Scale size={18}/>AgentProof AI</h2>
        <div className="rp-body">
          <p>Version {metadata.version}. The original code and documentation are licensed under the Apache License 2.0.
            They come without warranties of any kind.</p>
          <div className="flex flex-wrap gap-x-5 gap-y-2">
            <Out href="https://github.com/Ankit-builds1/agentproof-ai/blob/main/LICENSE">Project licence</Out>
            <Out href="https://github.com/Ankit-builds1/agentproof-ai">Source repository</Out>
          </div>
        </div>
      </section>
      <section className="panel">
        <h2 className="panel-title"><FileText size={18}/>Full notices</h2>
        <div className="rp-body">
          <p>Copyright statements and complete licence texts for Node.js, the dashboard packages and the web fonts, as plain text.</p>
          <a className="btn justify-self-start" href="/third-party-notices.txt" target="_blank" rel="noopener noreferrer">
            Third-party notices<ArrowUpRight size={15}/></a>
        </div>
      </section>
      <section className="panel inspection">
        <h2 className="panel-title"><Package size={18}/>Sent to your browser<span className="count">{count} components</span></h2>
        <dl className="lc-groups">{groups.map(([licence,items])=><div key={licence}>
          <dt><Out href={texts[licence]!}>{licence}</Out></dt>
          <dd><ul>{items.map(([name,version])=><li key={name}><b>{name}</b> <span>{version}</span></li>)}</ul></dd>
        </div>)}</dl>
      </section>
    </div>
  </>;
}

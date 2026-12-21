"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";

export function Guide({ children, className }: { children: React.ReactNode; className: string }) {
  return <Dialog.Root>
    <Dialog.Trigger className={className}>{children}</Dialog.Trigger>
    <Dialog.Portal>
      <Dialog.Overlay className="shade"/>
      <Dialog.Content className="guide panel">
        <Dialog.Title className="text-xl font-bold">Local quickstart</Dialog.Title>
        <Dialog.Close className="icon close" aria-label="Close quickstart"><X size={18}/></Dialog.Close>
        <Dialog.Description>Download the <a href="https://github.com/Ankit-builds1/agentproof-ai" target="_blank" rel="noopener noreferrer">AgentProof AI repository</a> and start Docker with Compose.</Dialog.Description>
        <h3>1. Start the services from the repository root</h3>
        <pre>docker compose up --build</pre>
        <h3>2. Open the local dashboard</h3>
        <p>Visit <code>http://127.0.0.1:3000</code> on the same machine. The container handles owner authentication internally.</p>
        <h3>3. Record a fixture run</h3>
        <p>Select New run, choose Reference or Faulty, then confirm. To run the API separately, see the <a href="https://github.com/Ankit-builds1/agentproof-ai/blob/main/docs/ap-05-local-api.md" target="_blank" rel="noopener noreferrer">Python SDK example</a>. Standalone CLI evaluations do not create database runs.</p>
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>;
}

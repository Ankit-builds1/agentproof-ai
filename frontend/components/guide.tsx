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
        <Dialog.Description>Start in the repository root. Set the same private AGENTPROOF_API_TOKEN in both server environments.</Dialog.Description>
        <h3>1. Start the API</h3>
        <pre>{["uv sync --locked","uv run --locked python -m alembic upgrade head","uv run --locked python -m agentproof.api.main"].join("\n")}</pre>
        <h3>2. Start the dashboard in a second terminal</h3>
        <pre>{["cd frontend","npm ci","npm run dev"].join("\n")}</pre>
        <h3>3. Record a fixture run</h3>
        <p>Select New run, choose Reference or Faulty, then confirm. You can also use the <a href="https://github.com/Ankit-builds1/agentproof-ai/blob/main/docs/ap-05-local-api.md" target="_blank" rel="noopener noreferrer">Python SDK example</a>. Standalone CLI evaluations do not create database runs.</p>
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>;
}

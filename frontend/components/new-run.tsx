"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { CheckCircle2, FlaskConical, LoaderCircle, Play, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { messages, type Failure } from "../lib/connection";
import { submit } from "../lib/run-client";
import type { Submission } from "../lib/runs";

export function NewRun({ disabled }: { disabled: boolean }) {
  const router = useRouter();
  const [open,setOpen] = useState(false);
  const [fixture,setFixture] = useState<Submission["fixture"]>("reference");
  const [pending,setPending] = useState(false);
  const [error,setError] = useState<Failure>();
  const intent = useRef<Submission | null>(null);
  const sending = useRef(false);

  async function confirm() {
    if (sending.current) return;
    sending.current = true;
    setPending(true);
    setError(undefined);
    intent.current ??= {fixture, request_key:crypto.randomUUID()};
    const result = await submit(intent.current);
    if ("error" in result) {
      sending.current = false;
      setPending(false);
      setError(result.error);
      return;
    }
    router.push("/runs/" + result.data.id);
  }

  return <Dialog.Root open={open} onOpenChange={value => {
    if (!sending.current) setOpen(value);
  }}>
    <Dialog.Trigger className="btn primary" disabled={disabled}><Play size={15} fill="currentColor"/>New run</Dialog.Trigger>
    <Dialog.Portal>
      <Dialog.Overlay className="shade"/>
      <Dialog.Content className="panel guide submit-dialog">
        <Dialog.Title className="text-xl font-bold">New fixture run</Dialog.Title>
        <Dialog.Close className="icon close" disabled={pending} aria-label="Close"><X size={18}/></Dialog.Close>
        <Dialog.Description>Run the packaged support suite against a synthetic agent. The local API saves the execution and its decision.</Dialog.Description>
        <fieldset disabled={pending || !!error}>
          <legend className="caption">Select fixture</legend>
          {(["reference","faulty"] as const).map(profile => {
            const Icon = profile === "reference" ? CheckCircle2 : FlaskConical;
            return <label key={profile} className="fixture">
              <Icon size={21}/>
              <span><b>{profile === "reference" ? "Reference" : "Faulty"}</b>
                <small>{profile === "reference" ? "Baseline support agent" : "Support agent with seeded failures"}</small>
              </span>
              <input type="radio" name="fixture" value={profile} checked={fixture === profile}
                onChange={() => setFixture(profile)}/>
            </label>;
          })}
        </fieldset>
        {error && <p role="alert">{messages[error]} Retry reuses this request. Check Runs before starting a different one.</p>}
        <div className="mt-6 flex justify-end gap-3">
          <Dialog.Close className="btn" disabled={pending} onClick={() => {
            intent.current = null;
            setError(undefined);
          }}>{error ? "Discard request" : "Cancel"}</Dialog.Close>
          <button className="btn primary" disabled={pending} onClick={confirm}>
            {pending && <LoaderCircle className="motion-safe:animate-spin" size={16}/>}
            {pending ? "Submitting…" : error ? "Retry submission" : "Confirm run"}
          </button>
        </div>
      </Dialog.Content>
    </Dialog.Portal>
  </Dialog.Root>;
}

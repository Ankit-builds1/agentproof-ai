"use client";

import * as Dialog from "@radix-ui/react-dialog";
import { ArrowUpRight, BookOpen, FileText, Cable, ChevronRight, LayoutGrid, Menu, Monitor, PanelLeft, X, LockKeyhole, SquareTerminal } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { StatusProvider, useStatus } from "./status";
import { Guide } from "./guide";
import metadata from "../package.json";
import { isDemo, isStatic } from "../lib/mode";
import { ClipboardCheck, ListChecks, Workflow, GitCompare, Files } from "lucide-react";

function Brand() {
  return <div className="brand flex items-center gap-2.5">
    <svg width="34" height="38" viewBox="0 0 36 40" fill="none" aria-hidden="true">
      <path d="M18 1 34 7v12c0 9-8 16-16 20C9 35 2 28 2 19V7Z" fill="#467aff"/>
      <path d="M18 1 2 7v12c0 9 7 16 16 20V1" fill="#82b5ff"/>
      <path d="M18 7 29 11v8c0 6-5 11-11 14C12 30 7 25 7 19v-8Z" fill="#10234c"/>
      <path d="m12 19 4 4 8-9" stroke="#d2e6ff" strokeWidth="3.2" strokeLinejoin="round" strokeLinecap="round"/>
    </svg>
    <span>AgentProof <span className="text-blue-400">AI</span></span>
  </div>;
}

const pages = [
  { href: "/", title: "Overview", Icon: LayoutGrid },
  { href: "/runs", title: isDemo ? "Run History" : "Runs", Icon: ListChecks },
  { href: "/trace", title: "Trace Explorer", Icon: Workflow },
  { href: "/findings", title: "Findings & Evidence", Icon: ClipboardCheck },
  { href: "/compare", title: "Compare Runs", Icon: GitCompare },
  { href: "/reports", title: isDemo ? "Reports & Replay" : "Reports", Icon: Files },
  { href: "/connection", title: isStatic ? "Site Status" : "Connection", Icon: Cable },
];

const licences = { href: "/licences", title: "Licences & Notices" };
function place(path: string) {
  return [...pages, licences].find(page => page.href === path)?.title
    ?? (path.startsWith("/runs/") ? "Run details" : "Page not found");
}

// The static site uses folder addresses, such as /findings/.
function useRoute() {
  return usePathname().replace(/(.)\/$/, "$1");
}

function Navigation({ onNavigate }: { onNavigate?: () => void }) {
  const path = useRoute();
  return <>
    <Brand />
    <nav aria-label="Workspace" className="flex flex-1 flex-col">
      <div className="caption">Workspace</div>
      {pages.map(({ href, title, Icon }) => (
        <Link key={href} href={href} onClick={onNavigate} className="nav-item"
          aria-current={path === href || path.startsWith(href+"/") ? "page" : undefined}>
          <Icon size={18} />{title}
        </Link>
      ))}
      <div className="caption">Resources</div>
      <Guide className="nav-item"><SquareTerminal size={18}/>Quickstart</Guide>
      <a className="nav-item" href="https://github.com/Ankit-builds1/agentproof-ai/tree/main/docs"
        target="_blank" rel="noopener noreferrer">
        <BookOpen size={18}/>Documentation<ArrowUpRight size={15} className="ml-auto"/>
      </a>
      <Link className="nav-item" href={licences.href} onClick={onNavigate} aria-current={path === licences.href ? "page" : undefined}>
        <FileText size={18}/>{licences.title}
      </Link>
    </nav>
    <div className="side-foot flex items-center gap-3">
      <Monitor size={19}/>{isDemo ? "Public demo" : "Local workspace"}<span title="Application version" className="ml-auto font-mono text-xs">v{metadata.version}</span>
    </div>
  </>;
}

function TopBar({ toggle, expanded }: { toggle: () => void; expanded: boolean }) {
  const [open, setOpen] = useState(false);
  const { state } = useStatus();
  const path = useRoute();
  return <header className="flex items-center gap-3">
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger className="icon mobile" aria-label="Open navigation"><Menu size={20}/></Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="shade" />
        <Dialog.Content className="side drawer" aria-describedby={undefined}>
          <Dialog.Title className="sr-only">Navigation</Dialog.Title>
          <Dialog.Close className="icon close" aria-label="Close navigation"><X size={18}/></Dialog.Close>
          <Navigation onNavigate={() => setOpen(false)} />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
    <button className="icon desktop" onClick={toggle} aria-expanded={expanded} aria-label="Toggle sidebar">
      <PanelLeft size={18}/>
    </button>
    <div className="desktop items-center gap-3 text-muted">
      <span className="divider"/>Workspace<ChevronRight size={14}/>
    </div>
    <span className="desktop">{place(path)}</span>
    <span className="mobile font-bold">AgentProof AI</span>
    <div className="ml-auto flex items-center gap-4">
      <span className="desktop items-center gap-2 text-muted"><LockKeyhole size={14}/>{isDemo ? "Read only" : "Local only"}</span>
      <span className="desktop divider"/>
      <span role="status">
        <Link href="/connection" className={"indicator " + state.status}>
          <i/>{state.status === "connected" ? (isStatic ? "Data loaded" : "Connected") : state.status === "loading" ? "Checking" : "Unavailable"}
        </Link>
      </span>
    </div>
  </header>;
}

export function Shell({ children }: { children: React.ReactNode }) {
  const [expanded, setExpanded] = useState(true);
  return <StatusProvider>
    <a className="skip" href="#main">Skip to content</a>
    <div className="flex min-h-dvh">
      {expanded && <aside className="side desktop"><Navigation/></aside>}
      <div className="min-w-0 flex-1">
        <TopBar expanded={expanded} toggle={() => setExpanded(value => !value)} />
        <main id="main" tabIndex={-1}>
          {isDemo && <div className="mb-6 rounded-lg border border-blue-400/30 bg-blue-500/10 px-4 py-3 text-sm leading-6">
            <strong className="mr-2 text-blue-300">Read-only demo</strong>
            Reference and Faulty are synthetic runs. Execution and uploads are disabled.{" "}
            <Guide className="inner-link">Run the full version locally</Guide>
          </div>}
          {children}
        </main>
      </div>
    </div>
  </StatusProvider>;
}

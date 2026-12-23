"use client";

export default function ErrorPage({reset}:{reset:()=>void}) {
  return <div className="panel notice" role="alert">
    <h1>Something went wrong</h1><p>This page could not be shown. The recorded runs are unchanged.</p>
    <button className="btn" onClick={reset}>Try again</button>
  </div>;
}

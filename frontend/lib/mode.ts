// The static site shows the same demo from recorded files. It has no server and no API.
export const isStatic = process.env.AGENTPROOF_STATIC === "1";
export const isDemo = process.env.AGENTPROOF_VIEW === "demo";

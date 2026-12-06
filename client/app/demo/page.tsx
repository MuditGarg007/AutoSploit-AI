// Public demo run. Renders the real engagement cockpit (the same component the
// signed-in product uses) driven by the scripted OWASP Juice Shop mock stream,
// so a landing visitor watches a run that is indistinguishable from a live one.
// No control plane is touched and no model budget is spent: `demo` forces the
// mock source inside LiveEngagement regardless of NEXT_PUBLIC_API_URL.
//
// Deliberately NOT wrapped in DashboardShell: that shell's client auth gate
// bounces signed-out visitors to /login, and this page is meant to be viewable
// by anyone on the marketing site. The cockpit carries its own bar, and `demo`
// re-points its navigation back to the landing page.
import type { Metadata } from "next";
import LiveEngagement from "@/components/dashboard/LiveEngagement";

export const metadata: Metadata = {
  title: "Demo run: AutoSploit AI",
  description:
    "Watch a scripted AutoSploit AI engagement against OWASP Juice Shop, rendered in the real live cockpit.",
};

export default function DemoPage() {
  return (
    <div className="min-h-screen bg-canvas">
      <LiveEngagement id="eng_demo" repo="bkimminich/juice-shop" demo />
    </div>
  );
}

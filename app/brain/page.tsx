// The linked view of the budget books. It is one self-contained page in public/foundry-app, so the same files also run outside this site.
export const metadata = { title: "Brain" };
export default function Brain() {
  return <iframe id="brain-frame" title="Brain: ships, budgets and dollars, linked" src="/foundry-app/brain.html" className="kh-frame" />;
}

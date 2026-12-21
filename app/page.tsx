// The command center: the 3D building in public/foundry-app. It talks to the same /api/bridge proxy as every other page.
export default function Home() {
  return (
    <iframe
      id="foundry-frame"
      title="MACLLP command center"
      src="/foundry-app/index.html"
      className="-mx-6 -my-8 block h-[calc(100svh-4.75rem)] w-[calc(100%+3rem)] border-0 lg:-mx-10 lg:w-[calc(100%+5rem)]"
    />
  );
}

import type { Metadata } from "next";
import "./studio.css";

export const metadata: Metadata = {
  title: "Sur Practice Studio",
  description: "Listen, sing and practice one phrase at a time.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
